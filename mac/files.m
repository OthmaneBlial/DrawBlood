// AppKit services not exposed by pkg/ui. All state is confined to the main thread.
#import <AppKit/AppKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

static NSURL *pending;
static CGFloat scale = 1;
static NSPoint cursor;

@interface DBFiles : NSObject
@end

@implementation DBFiles
- (void)openDocument:(id)sender {
    NSOpenPanel *panel = NSOpenPanel.openPanel;
    panel.allowedContentTypes = @[[UTType typeWithFilenameExtension:@"drawio"], UTTypeXML];
    panel.allowsMultipleSelection = NO;
    if ([panel runModal] == NSModalResponseOK) pending = panel.URL;
}

- (void)openEvent:(NSAppleEventDescriptor *)event reply:(NSAppleEventDescriptor *)reply {
    NSURL *file = [[[event paramDescriptorForKeyword:keyDirectObject] descriptorAtIndex:1] fileURLValue];
    if (file.isFileURL) pending = file;
}
@end

void db_prepare(void) {
    static DBFiles *files;
    files = [DBFiles new];
    NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
    [center addObserverForName:NSApplicationWillFinishLaunchingNotification object:nil queue:nil
                    usingBlock:^(NSNotification *note) {
        [NSAppleEventManager.sharedAppleEventManager setEventHandler:files
            andSelector:@selector(openEvent:reply:) forEventClass:kCoreEventClass andEventID:kAEOpenDocuments];
    }];
    [center addObserverForName:NSApplicationDidFinishLaunchingNotification object:nil queue:nil
                    usingBlock:^(NSNotification *note) {
        NSMenu *menu = [[NSMenu alloc] initWithTitle:@"File"];
        [menu addItemWithTitle:@"Open…" action:@selector(openDocument:) keyEquivalent:@"o"].target = files;
        [NSApp.mainMenu insertItemWithTitle:@"File" action:nil keyEquivalent:@"" atIndex:1].submenu = menu;
        [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskMagnify handler:^NSEvent *(NSEvent *e) {
            if (e.window != NSApp.mainWindow) return e;
            cursor = e.locationInWindow;
            cursor.y = NSHeight(e.window.contentView.bounds) - cursor.y;
            scale *= 1 + e.magnification;
            return nil;
        }];
    }];
}

size_t db_file(uint32_t source, uint8_t *bytes, size_t capacity) {
    @autoreleasepool {
        if (source == 1) [[DBFiles new] openDocument:nil];
        NSURL *url = source == 2 ? [NSBundle.mainBundle URLForResource:@"Dispatch" withExtension:@"drawio"] : pending;
        if (!url) return 0;
        if (source != 2) pending = nil;
        NSData *data = [url.path dataUsingEncoding:NSUTF8StringEncoding];
        if (data.length > capacity) return 0;
        [data getBytes:bytes length:data.length];
        return data.length;
    }
}

float db_pinch(float *x, float *y) {
    *x = cursor.x;
    *y = cursor.y;
    float factor = scale;
    scale = 1;
    return factor;
}
