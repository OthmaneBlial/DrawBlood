// AppKit services not exposed by pkg/ui. All state is confined to the main thread.
#import <AppKit/AppKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

static NSURL *pending;
static CGFloat scale = 1;
static NSPoint cursor;
static uint32_t commands[64];
static size_t firstCommand, commandCount;

@interface DBFiles : NSObject
@end

@implementation DBFiles
- (void)selectCommand:(NSMenuItem *)sender {
    if (commandCount < 64) commands[commandCount++] = (uint32_t)sender.tag;
}

- (void)add:(NSString *)label key:(NSString *)key to:(NSMenu *)menu {
    // Let pkg/ui receive repeated zoom keys directly. AppKit otherwise waits
    // for the menu highlight on each step before the next frame can appear.
    BOOL zoom = [key isEqualToString:@"+"] || [key isEqualToString:@"-"];
    NSMenuItem *item = [menu addItemWithTitle:label action:@selector(selectCommand:) keyEquivalent:zoom ? @"" : key];
    item.target = self;
    item.tag = [key characterAtIndex:0];
}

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
        for (NSMenuItem *item in NSApp.mainMenu.itemArray) {
            NSMenu *sub = item.submenu;
            if ([sub.title isEqualToString:@"Edit"]) {
                [sub addItem:NSMenuItem.separatorItem];
                [files add:@"Find on Page…" key:@"f" to:sub];
            } else if ([sub.title isEqualToString:@"View"]) {
                [sub addItem:NSMenuItem.separatorItem];
                [files add:@"Zoom In" key:@"+" to:sub];
                [files add:@"Zoom Out" key:@"-" to:sub];
                [files add:@"Actual Size" key:@"1" to:sub];
                [files add:@"Fit Page" key:@"0" to:sub];
                [sub addItem:NSMenuItem.separatorItem];
                [files add:@"Previous Page" key:@"[" to:sub];
                [files add:@"Next Page" key:@"]" to:sub];
            }
        }
        [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskMagnify handler:^NSEvent *(NSEvent *e) {
            if (e.window != NSApp.mainWindow) return e;
            cursor = e.locationInWindow;
            cursor.y = NSHeight(e.window.contentView.bounds) - cursor.y;
            scale *= 1 + e.magnification;
            return nil;
        }];
    }];
}

// Route AppKit's menu selections through the same Blood key bindings.
uint32_t db_command(void) {
    if (firstCommand < commandCount) return commands[firstCommand++];
    firstCommand = commandCount = 0;
    return 0;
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
