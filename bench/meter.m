// One fresh process per trial. Observe only its own window, including when covered.
#import <AppKit/AppKit.h>
#import <ScreenCaptureKit/ScreenCaptureKit.h>
#import <libproc.h>
#import <mach/mach_time.h>
#import <sys/resource.h>

static double msPerTick;
static double now(void) { return mach_absolute_time() * msPerTick; }
static double start, first, probe, response, burst, lastSample;
static int sent, samples, processes, maxInterval;
static int frontSteps, maxSendLag;
static BOOL probeFront;
static uint64_t peakRSS, peakFootprint;
static NSTask *task;
static SCStream *stream;
static dispatch_source_t timer, sampler;
static dispatch_queue_t memoryQueue;
static CGWindowID windowID;
static BOOL named, raised;
static NSMutableArray *changes;
static NSString *output;
static NSDictionary *bounds;
static const int steps = 60, interval = 50;
static BOOL finished, extended;

// Resident pages can be shared. Also record the kernel's physical footprint charge.
struct Memory { uint64_t rss, footprint; int count; };
static void sample(pid_t pid, struct Memory *result) {
    struct rusage_info_v4 r = {0};
    if (!proc_pid_rusage(pid, RUSAGE_INFO_V4, (rusage_info_t *)&r)) {
        result->rss += r.ri_resident_size;
        result->footprint += r.ri_phys_footprint;
        result->count++;
    }
    pid_t children[128] = {0};
    int count = proc_listchildpids(pid, children, sizeof children);
    for (int i = 0; i < count && i < 128 && children[i] > 0; i++) sample(children[i], result);
}

static BOOL frontmost(void) {
    return NSWorkspace.sharedWorkspace.frontmostApplication.processIdentifier == task.processIdentifier;
}

static void zoom(BOOL in) {
    for (int down = 1; down >= 0; down--) {
        CGEventRef key = CGEventCreateKeyboardEvent(NULL, in ? 69 : 78, down);
        CGEventSetFlags(key, kCGEventFlagMaskCommand);
        CGEventPostToPid(task.processIdentifier, key);
        CFRelease(key);
    }
}

static void saveShots(void);
static void finish(NSString *status) {
    if (finished) return;
    finished = YES;
    dispatch_source_cancel(sampler);
    dispatch_sync(memoryQueue, ^{});
    [stream stopCaptureWithCompletionHandler:nil];
    if (task.running) [task terminate];
    NSDictionary *record = @{
        @"app": task.executableURL.lastPathComponent, @"file": [task.arguments[0] lastPathComponent],
        @"status": status, @"window": bounds ?: @{}, @"first_ms": @(lround(first)),
        @"response_ms": @(lround(response)), @"probe_ms": @(lround(probe)),
        @"peak_rss": @(peakRSS), @"peak_footprint": @(peakFootprint), @"processes": @(processes),
        @"samples": @(samples), @"max_sample_gap_ms": @(maxInterval),
        @"probe_front": @(probeFront), @"front_steps": @(frontSteps), @"max_send_lag_ms": @(maxSendLag),
        @"burst_ms": @(steps * interval), @"sent": @(sent), @"changes_ms": changes,
        @"elapsed_ms": @(lround(now() - start))
    };
    NSData *data = [NSJSONSerialization dataWithJSONObject:record options:NSJSONWritingSortedKeys error:NULL];
    printf("%.*s\n", (int)data.length, (char *)data.bytes);
    fflush(stdout);
    saveShots();
    // Only the child created for this trial can be stopped here.
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 1500 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
        if (task.running) kill(task.processIdentifier, SIGKILL);
        exit(0);
    });
}

static void measureMemory(void) {
    double t = now() - start;
    struct Memory m = {0};
    sample(task.processIdentifier, &m);
    samples++;
    processes = MAX(processes, m.count);
    peakRSS = MAX(peakRSS, m.rss);
    peakFootprint = MAX(peakFootprint, m.footprint);
    maxInterval = MAX(maxInterval, (int)lround(t - lastSample));
    lastSample = t;
    if (peakRSS >= (5ULL << 30) || peakFootprint >= (8ULL << 30))
        dispatch_async(dispatch_get_main_queue(), ^{ finish(@"memory_limit"); });
}

static BOOL showingFile(void) {
    NSArray *info = CFBridgingRelease(CGWindowListCopyWindowInfo(kCGWindowListOptionIncludingWindow, windowID));
    NSString *title = info.firstObject[(id)kCGWindowName];
    return [title containsString:[task.arguments[0] lastPathComponent].stringByDeletingPathExtension];
}

static void tick(void) {
    if (finished) return;
    if (!task.running) { finish(@"exited"); return; }
    double t = now() - start;
    if (!first && t >= (extended ? 300000 : 90000)) { finish(@"open_timeout"); return; }
    static double nextCheck;
    if (!named && windowID && t >= nextCheck) { named = showingFile(); nextCheck = t + 30; }
    if (named && !raised) {
        raised = YES;
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
            AXUIElementRef app = AXUIElementCreateApplication(task.processIdentifier);
            AXUIElementSetMessagingTimeout(app, 0.3);
            AXUIElementSetAttributeValue(app, kAXFrontmostAttribute, kCFBooleanTrue);
            CFRelease(app);
        });
    }
    if (first && !probe) {
        probeFront = frontmost();
        if (!probeFront) {
            if (t - first > 1500) finish(@"focus_lost");
            return;
        }
        probe = now() - start;
        zoom(YES);
    }
    if (probe && !response && t - probe > (extended ? 60000 : 15000)) { finish(@"zoom_timeout"); return; }
    if (!response || t < response + 650) return;
    if (!burst) burst = t;
    if (sent < steps && t >= burst + sent * interval) {
        if (!frontmost()) { finish(@"focus_lost"); return; }
        frontSteps++;
        maxSendLag = MAX(maxSendLag, (int)lround(t - (burst + sent * interval)));
        zoom(sent % 10 < 5);
        sent++;
    }
    if (t >= burst + steps * interval + 750) finish(@"ok");
}

// Save two window-only audit images after a trial, outside the measured interval.
static NSMutableData *shots[2];
enum { W = 1180, H = 760 };
static void saveShots(void) {
    for (int i = 0; i < 2; i++) {
        if (!shots[i]) continue;
        unsigned char *p = shots[i].mutableBytes;
        for (int j = 0; j < W*H*4; j += 4) {
            uint8_t tmp = p[j]; p[j] = p[j+2]; p[j+2] = tmp;
        }
        NSBitmapImageRep *image = [[NSBitmapImageRep alloc] initWithBitmapDataPlanes:&p pixelsWide:W
            pixelsHigh:H bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO
            colorSpaceName:NSDeviceRGBColorSpace bitmapFormat:0 bytesPerRow:W*4 bitsPerPixel:32];
        NSData *bytes = [image representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
        [bytes writeToFile:[output stringByAppendingFormat:@"-%d.png", i] atomically:YES];
    }
}

@interface Frames : NSObject <SCStreamOutput, SCStreamDelegate>
@end
@implementation Frames
- (void)stream:(SCStream *)s didStopWithError:(NSError *)error {
    dispatch_async(dispatch_get_main_queue(), ^{ finish(@"capture_error"); });
}
- (void)stream:(SCStream *)s didOutputSampleBuffer:(CMSampleBufferRef)buffer ofType:(SCStreamOutputType)type {
    if (finished) return;
    NSArray *attachments = (__bridge NSArray *)CMSampleBufferGetSampleAttachmentsArray(buffer, false);
    NSDictionary *frame = attachments.firstObject;
    if ([frame[SCStreamFrameInfoStatus] intValue] != SCFrameStatusComplete) return;
    double t = [frame[SCStreamFrameInfoDisplayTime] unsignedLongLongValue] * msPerTick - start;
    if (t <= 0) return;
    CVPixelBufferRef image = CMSampleBufferGetImageBuffer(buffer);
    if (!image || CVPixelBufferGetWidth(image) != W || CVPixelBufferGetHeight(image) != H) return;
    CVPixelBufferLockBaseAddress(image, kCVPixelBufferLock_ReadOnly);
    size_t stride = CVPixelBufferGetBytesPerRow(image);
    const uint8_t *base = CVPixelBufferGetBaseAddress(image);
    // Splash screens dim the left sidebar, even after the filename appears.
    int light = 0;
    for (int y = 380; y < 510; y++) {
        const uint8_t *p = base + y * stride + 55 * 4;
        if (p[0] > 218 && p[1] > 218 && p[2] > 218) light++;
    }
    // Common canvas region. Look for cool fills in the fixtures.
    enum { X = 354, Y = 296, NX = 440, NY = 258 };
    static uint32_t previous[NY][NX];
    int colored = 0, changed = 0;
    for (int y = 0; y < NY; y++) {
        const uint8_t *p = base + (Y + y) * stride + X * 4;
        for (int x = 0; x < NX; x++, p += 4) {
            if (MAX(p[0], p[1]) > p[2] + 8 && p[1] > 94 && p[0] > 94) colored++;
            const uint8_t *old = (const uint8_t *)&previous[y][x];
            if (abs(p[0] - old[0]) + abs(p[1] - old[1]) + abs(p[2] - old[2]) >= 36) changed++;
            previous[y][x] = *(const uint32_t *)p;
        }
    }
    int capture = -1;
    if (!first && light >= 70 && colored >= 60 && (named || showingFile())) { first = t; capture = 0; }
    else if (probe && t >= probe && !response && light >= 70 && colored >= 60 && changed >= 240) { response = t; capture = 1; }
    if (burst && t >= burst && t < burst + steps * interval && changed >= 240) [changes addObject:@(lround(t - burst))];
    if (capture >= 0 && output) {
        NSMutableData *copy = [NSMutableData dataWithLength:W*H*4];
        for (int y = 0; y < H; y++) memcpy(copy.mutableBytes + y*W*4, base + y*stride, W*4);
        shots[capture] = copy;
    }
    CVPixelBufferUnlockBaseAddress(image, kCVPixelBufferLock_ReadOnly);
}
@end

static void attach(void) {
    [SCShareableContent getShareableContentExcludingDesktopWindows:YES onScreenWindowsOnly:YES
        completionHandler:^(SCShareableContent *content, NSError *error) {
        if (error) { dispatch_async(dispatch_get_main_queue(), ^{ finish(@"capture_error"); }); return; }
        for (SCWindow *window in content.windows) {
            if (window.owningApplication.processID != task.processIdentifier ||
                window.windowLayer || window.frame.size.width < 700) continue;
            AXUIElementRef app = AXUIElementCreateApplication(task.processIdentifier);
            AXUIElementSetMessagingTimeout(app, 0.25);
            AXUIElementSetAttributeValue(app, kAXFrontmostAttribute, kCFBooleanTrue);
            CFTypeRef ref = NULL;
            CGSize size = window.frame.size;
            if (AXUIElementCopyAttributeValue(app, kAXMainWindowAttribute, &ref) == kAXErrorSuccess) {
                CGSize ideal = CGSizeMake(W, H);
                AXValueRef value = AXValueCreate(kAXValueCGSizeType, &ideal);
                AXUIElementSetAttributeValue(ref, kAXSizeAttribute, value);
                CFRelease(value);
                if (AXUIElementCopyAttributeValue(ref, kAXSizeAttribute, (CFTypeRef *)&value) == kAXErrorSuccess) {
                    AXValueGetValue(value, kAXValueCGSizeType, &size);
                    CFRelease(value);
                }
                CFRelease(ref);
            }
            CFRelease(app);
            dispatch_async(dispatch_get_main_queue(), ^{
                if (finished) return;
                windowID = window.windowID;
                bounds = @{@"width": @(size.width), @"height": @(size.height), @"attached_ms": @(lround(now()-start))};
                SCContentFilter *filter = [[SCContentFilter alloc] initWithDesktopIndependentWindow:window];
                SCStreamConfiguration *config = [SCStreamConfiguration new];
                config.width = W; config.height = H; config.showsCursor = NO;
                config.ignoreShadowsSingleWindow = YES;
                config.pixelFormat = kCVPixelFormatType_32BGRA;
                config.minimumFrameInterval = CMTimeMake(1, 60);
                static Frames *frames;
                frames = [Frames new];
                stream = [[SCStream alloc] initWithFilter:filter configuration:config delegate:frames];
                if (![stream addStreamOutput:frames type:SCStreamOutputTypeScreen
                    sampleHandlerQueue:dispatch_get_main_queue() error:NULL]) { finish(@"capture_error"); return; }
                [stream startCaptureWithCompletionHandler:^(NSError *err) {
                    if (err) dispatch_async(dispatch_get_main_queue(), ^{ finish(@"capture_error"); });
                }];
            });
            return;
        }
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 15*NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
            if (!finished) attach();
        });
    }];
}

int main(int argc, char **argv) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        if (argc < 3 || !CGPreflightScreenCaptureAccess() || !CGPreflightPostEventAccess() || !AXIsProcessTrusted()) {
            fprintf(stderr, "Usage: meter executable file [flags...] (Screen Recording and Accessibility required)\n");
            return 2;
        }
        NSArray *args = NSProcessInfo.processInfo.arguments;
        output = NSProcessInfo.processInfo.environment[@"SNAPSHOT"];
        extended = [NSProcessInfo.processInfo.environment[@"EXTENDED"] boolValue];
        changes = [NSMutableArray new];
        task = [NSTask new];
        task.executableURL = [NSURL fileURLWithPath:args[1]];
        task.arguments = [args subarrayWithRange:NSMakeRange(2, argc - 2)];
        task.standardOutput = task.standardError = NSFileHandle.fileHandleWithNullDevice;
        timer = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, dispatch_get_main_queue());
        dispatch_source_set_event_handler(timer, ^{ tick(); });
        dispatch_source_set_timer(timer, DISPATCH_TIME_NOW, 2*NSEC_PER_MSEC, NSEC_PER_MSEC);
        mach_timebase_info_data_t clock;
        mach_timebase_info(&clock);
        msPerTick = (double)clock.numer / clock.denom / 1e6;
        CGEventRef warm = CGEventCreateKeyboardEvent(NULL, 69, true);
        CFRelease(warm);
        start = now();
        if (![task launchAndReturnError:NULL]) return 3;
        memoryQueue = dispatch_queue_create("bench.memory", DISPATCH_QUEUE_SERIAL);
        sampler = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, memoryQueue);
        dispatch_source_set_event_handler(sampler, ^{ measureMemory(); });
        dispatch_source_set_timer(sampler, DISPATCH_TIME_NOW, 10*NSEC_PER_MSEC, NSEC_PER_MSEC);
        dispatch_resume(sampler);
        dispatch_resume(timer);
        attach();
        CFRunLoopRun();
    }
}
