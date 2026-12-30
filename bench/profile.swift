// Reproduce the input used for sample and vmmap. This is separate from the timed trials.
import CoreGraphics
import Foundation

func launch(_ path: String, _ arguments: [String]) throws -> Process {
    let task = Process()
    task.executableURL = URL(fileURLWithPath: path)
    task.arguments = arguments
    try task.run()
    return task
}

func profile(_ name: String) throws {
    let file = URL(fileURLWithPath: "build/\(name).drawio")
    guard FileManager.default.isReadableFile(atPath: file.path) else { throw CocoaError(.fileReadNoSuchFile) }
    let viewer = try launch("build/DrawBlood-profile", [file.path])
    defer { if viewer.isRunning { viewer.terminate() } }
    let pid = viewer.processIdentifier
    let sampler = try launch("/usr/bin/sample", ["\(pid)", "6", "1", "-file", "build/\(name).sample"])
    usleep(1_400_000)
    for step in 0..<160 {
        guard viewer.isRunning else { throw CocoaError(.executableLoad) }
        for down in [true, false] {
            let key: CGKeyCode = step % 40 < 20 ? 78 : 69
            guard let event = CGEvent(keyboardEventSource: nil, virtualKey: key, keyDown: down)
            else { throw CocoaError(.featureUnsupported) }
            event.flags = .maskCommand
            event.postToPid(pid)
        }
        usleep(22_000)
    }
    sampler.waitUntilExit()
    guard sampler.terminationStatus == 0, viewer.isRunning else { throw CocoaError(.executableLoad) }
    let memory = try launch("/usr/bin/vmmap", ["-summary", "\(pid)"])
    memory.waitUntilExit()
    guard memory.terminationStatus == 0 else { throw CocoaError(.executableLoad) }
}

guard CommandLine.arguments.count == 2, ["grid", "grid-z"].contains(CommandLine.arguments[1]),
      CGPreflightPostEventAccess() else {
    print("Usage: build/profile grid|grid-z (requires Accessibility)")
    exit(2)
}
try profile(CommandLine.arguments[1])
