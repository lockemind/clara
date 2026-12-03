// clara-audio — the Core Audio side of Clara's call routing: finds output devices, reads and
// sets the system output, and (later) builds "Clara Call Output". Bash keeps the session logic;
// every decision about devices lives here, so no device name is ever quoted through a shell.
// Build: swiftc -O clara-audio.swift -o clara-audio
import CoreAudio
import Foundation

struct AudioError: Error { let message: String }

// MARK: - Property access

func address(_ selector: AudioObjectPropertySelector,
             _ scope: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal) -> AudioObjectPropertyAddress {
    AudioObjectPropertyAddress(mSelector: selector, mScope: scope, mElement: kAudioObjectPropertyElementMain)
}

func check(_ status: OSStatus, _ what: String) throws {
    guard status == noErr else { throw AudioError(message: "\(what) failed (OSStatus \(status))") }
}

/// A fixed-size property (an ID, a flag, a transport type).
func scalar<T: BitwiseCopyable>(_ object: AudioObjectID, _ addr: AudioObjectPropertyAddress, _ initial: T) throws -> T {
    var addr = addr, value = initial, size = UInt32(MemoryLayout<T>.size)
    try check(AudioObjectGetPropertyData(object, &addr, 0, nil, &size, &value), "reading property \(addr.mSelector)")
    return value
}

/// An array property (the device list).
func array<T: BitwiseCopyable>(_ object: AudioObjectID, _ addr: AudioObjectPropertyAddress, _ zero: T) throws -> [T] {
    var addr = addr, size: UInt32 = 0
    try check(AudioObjectGetPropertyDataSize(object, &addr, 0, nil, &size), "sizing property \(addr.mSelector)")
    var values = [T](repeating: zero, count: Int(size) / MemoryLayout<T>.stride)
    try check(AudioObjectGetPropertyData(object, &addr, 0, nil, &size, &values), "reading property \(addr.mSelector)")
    return values
}

/// A CoreFoundation property (a name, a UID, the subdevice list). Core Audio hands back a +1 reference.
func cfProperty<T: AnyObject>(_ object: AudioObjectID, _ addr: AudioObjectPropertyAddress) throws -> T? {
    var addr = addr, value: Unmanaged<CFTypeRef>?, size = UInt32(MemoryLayout<Unmanaged<CFTypeRef>?>.size)
    try check(AudioObjectGetPropertyData(object, &addr, 0, nil, &size, &value), "reading property \(addr.mSelector)")
    return value?.takeRetainedValue() as? T
}

func string(_ object: AudioObjectID, _ selector: AudioObjectPropertySelector) throws -> String {
    let value: CFString? = try cfProperty(object, address(selector))
    return (value as String?) ?? ""
}

/// Channels the device has in `scope` (0 = it isn't an input, or an output).
func channels(_ object: AudioObjectID, _ scope: AudioObjectPropertyScope) -> Int {
    var addr = address(kAudioDevicePropertyStreamConfiguration, scope), size: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(object, &addr, 0, nil, &size) == noErr, size > 0 else { return 0 }
    let raw = UnsafeMutableRawPointer.allocate(byteCount: Int(size), alignment: MemoryLayout<AudioBufferList>.alignment)
    defer { raw.deallocate() }
    guard AudioObjectGetPropertyData(object, &addr, 0, nil, &size, raw) == noErr else { return 0 }
    let list = UnsafeMutableAudioBufferListPointer(raw.assumingMemoryBound(to: AudioBufferList.self))
    return list.reduce(0) { $0 + Int($1.mNumberChannels) }
}

// MARK: - Devices

struct Device {
    let id: AudioObjectID
    let uid: String
    let name: String
    let transport: UInt32
    let isOutput: Bool
    let isInput: Bool
    /// UIDs of the devices an aggregate (a Multi-Output Device too) is made of; empty otherwise.
    let subdeviceUIDs: [String]

    var isAggregate: Bool { transport == kAudioDeviceTransportTypeAggregate }

    init(_ id: AudioObjectID) throws {
        self.id = id
        uid = try string(id, kAudioDevicePropertyDeviceUID)
        name = try string(id, kAudioObjectPropertyName)
        transport = (try? scalar(id, address(kAudioDevicePropertyTransportType), UInt32(0))) ?? 0
        isOutput = channels(id, kAudioObjectPropertyScopeOutput) > 0
        isInput = channels(id, kAudioObjectPropertyScopeInput) > 0
        if transport == kAudioDeviceTransportTypeAggregate {
            let subs: CFArray? = try? cfProperty(id, address(kAudioAggregateDevicePropertyFullSubDeviceList))
            subdeviceUIDs = (subs as? [String]) ?? []
        } else {
            subdeviceUIDs = []
        }
    }
}

func allDevices() throws -> [Device] {
    let ids = try array(AudioObjectID(kAudioObjectSystemObject), address(kAudioHardwarePropertyDevices), AudioObjectID(0))
    return ids.compactMap { try? Device($0) }
}

func outputDevices() throws -> [Device] { try allDevices().filter(\.isOutput) }

func device(uid: String) throws -> Device? { try allDevices().first { $0.uid == uid } }

/// The one device called exactly `name` among `devices`. Names aren't unique (two "DELL U2518D"
/// outputs), so several matches are an error rather than a guess.
func device(named name: String, in devices: [Device]) throws -> Device {
    let found = devices.filter { $0.name == name }
    if found.isEmpty { throw AudioError(message: "\"\(name)\" was not found") }
    if found.count > 1 { throw AudioError(message: "\(found.count) devices are called \"\(name)\"") }
    return found[0]
}

func defaultOutput() throws -> Device {
    let id = try scalar(AudioObjectID(kAudioObjectSystemObject),
                        address(kAudioHardwarePropertyDefaultOutputDevice), AudioObjectID(0))
    return try Device(id)
}

func setDefaultOutput(_ device: Device) throws {
    var addr = address(kAudioHardwarePropertyDefaultOutputDevice), id = device.id
    try check(AudioObjectSetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil,
                                         UInt32(MemoryLayout<AudioObjectID>.size), &id),
              "switching the output to \"\(device.name)\"")
}

// MARK: - Clara Call Output

let callOutputName = "Clara Call Output"
let callOutputUID = "com.clara.call-output"

/// The capture device, by the exact name record.py opens.
func captureDevice(_ name: String) throws -> Device {
    do { return try device(named: name, in: allDevices()) } catch let error as AudioError {
        throw AudioError(message: "\(callOutputName) couldn't be built: \(error.message)")
    }
}

/// True when audio played to `output` already reaches the capture device: it is the capture
/// device, or an aggregate (a hand-made "Calls Output") that contains it.
func reaches(_ output: Device, _ capture: Device) -> Bool {
    output.uid == capture.uid || output.subdeviceUIDs.contains(capture.uid)
}

func destroy(_ device: Device) throws {
    try check(AudioHardwareDestroyAggregateDevice(device.id), "deleting \"\(device.name)\"")
}

/// Builds the Multi-Output Device exactly as it was measured correct by hand: `output` first with
/// drift correction, then the capture device as the clock (main subdevice) without it.
func build(from output: Device, capture: Device) throws -> Device {
    let description: [String: Any] = [
        kAudioAggregateDeviceNameKey: callOutputName,
        kAudioAggregateDeviceUIDKey: callOutputUID,
        kAudioAggregateDeviceIsPrivateKey: 0,  // public: the call app must be able to play to it
        kAudioAggregateDeviceIsStackedKey: 1,  // stacked = every subdevice plays the same audio
        kAudioAggregateDeviceMainSubDeviceKey: capture.uid,
        kAudioAggregateDeviceSubDeviceListKey: [
            [kAudioSubDeviceUIDKey: output.uid, kAudioSubDeviceDriftCompensationKey: 1],
            [kAudioSubDeviceUIDKey: capture.uid, kAudioSubDeviceDriftCompensationKey: 0],
        ],
    ]
    var id = AudioObjectID(0)
    try check(AudioHardwareCreateAggregateDevice(description as CFDictionary, &id),
              "building \(callOutputName) from \"\(output.name)\"")
    // The new device takes a moment to publish its streams; switching before that can fail.
    for _ in 0..<40 {
        if let built = try? Device(id), built.isOutput { return built }
        RunLoop.current.run(until: Date().addingTimeInterval(0.05))
    }
    throw AudioError(message: "\(callOutputName) was created but never became an output")
}

/// `start <capture name>`: prints `switched <uid of the previous output>` or `unchanged <why>`.
func start(capture name: String) throws {
    let capture = try captureDevice(name)
    var current = try defaultOutput()

    // A leftover from a call that crashed: if it is the current output, the output in use is the
    // one inside it; either way it goes, so exactly one Clara Call Output exists afterwards.
    if let leftover = try device(uid: callOutputUID) {
        var inUse: Device?
        if leftover.uid == current.uid,
           let uid = leftover.subdeviceUIDs.first(where: { $0 != capture.uid }) {
            inUse = try device(uid: uid)
        }
        try destroy(leftover)
        current = try inUse ?? settledOutput()  // headset gone: take what macOS picked instead
    }

    if reaches(current, capture) {
        print("unchanged output \"\(current.name)\" already reaches \"\(capture.name)\"")
        return
    }

    let built = try build(from: current, capture: capture)
    do { try setDefaultOutput(built) } catch {
        try? destroy(built)
        throw error
    }
    print("switched \(current.uid)")
}

/// The system output once macOS has moved off a device that was just deleted: for a moment the
/// default still names the deleted device and reading it fails.
func settledOutput() throws -> Device {
    for _ in 0..<40 {
        if let output = try? defaultOutput(), output.uid != callOutputUID { return output }
        RunLoop.current.run(until: Date().addingTimeInterval(0.05))
    }
    return try defaultOutput()
}

/// `stop <uid-or-name>`: switches back to the output remembered at start, then deletes Clara Call
/// Output. A name is accepted for sessions started before prev_output held UIDs; it must match
/// exactly one output. Prints `restored <name>` or `restored nothing: <why>`.
func stop(previous target: String) throws {
    let outputs = try outputDevices()
    var back = outputs.first { $0.uid == target }
    var why = "\"\(target)\" is not connected"
    if back == nil {
        do { back = try device(named: target, in: outputs) } catch let error as AudioError {
            if !error.message.hasSuffix("was not found") { why = error.message }
        }
    }
    if let back, back.uid != callOutputUID { try setDefaultOutput(back) }
    if let leftover = try device(uid: callOutputUID) { try destroy(leftover) }

    if let back, back.uid != callOutputUID {
        print("restored \(back.name)")
    } else {
        // Deleting the current output makes macOS pick another one; say which.
        print("restored nothing: \(why); the output is now \"\(try settledOutput().name)\"")
    }
}

/// `describe <capture name>`: what `start` would do now, as one sentence. Reads only.
func describe(capture name: String) throws {
    let capture = try captureDevice(name)
    var current = try defaultOutput()
    if current.uid == callOutputUID,
       let uid = current.subdeviceUIDs.first(where: { $0 != capture.uid }), let inside = try device(uid: uid) {
        current = inside  // a leftover: start rebuilds from the output inside it
    }
    if reaches(current, capture) {
        print("the next call plays to \"\(current.name)\" as it is: it already reaches \"\(capture.name)\"")
    } else {
        print("the next call is heard on \"\(current.name)\" and recorded through \"\(capture.name)\"")
    }
}

// MARK: - Commands

/// A transport type's four-character code, e.g. "bltn" (built-in), "usb ", "blue", "grup" (aggregate).
func fourCC(_ value: UInt32) -> String {
    let bytes = [24, 16, 8, 0].map { UInt8((value >> $0) & 0xff) }
    return bytes.allSatisfy({ $0 >= 32 && $0 < 127 }) ? String(decoding: bytes, as: UTF8.self) : String(value)
}

// Debug: one output per line, tab-separated, "*" on the current one; for aggregates, the clock and
// drift lines. CLAUDE.md points here for finding a device's UID by hand.
func list() throws {
    let current = try defaultOutput().uid
    for d in try outputDevices() {
        let mark = d.uid == current ? "*" : " "
        let subs = d.subdeviceUIDs.isEmpty ? "" : "\t[" + d.subdeviceUIDs.joined(separator: ", ") + "]"
        print("\(mark) \(d.name)\t\(d.uid)\t\(fourCC(d.transport))\(subs)")
        if d.isAggregate { try printClock(d) }
    }
}

// Debug: an aggregate's clock and which subdevices have drift correction (what Audio MIDI Setup shows).
func printClock(_ d: Device) throws {
    let main: CFString? = try? cfProperty(d.id, address(kAudioAggregateDevicePropertyMainSubDevice))
    // The drift setting lives on the aggregate's own subdevice objects (its owned objects of class
    // 'asub'); the active subdevice list holds the real devices, which have no such property.
    let owned = (try? array(d.id, address(kAudioObjectPropertyOwnedObjects), AudioObjectID(0))) ?? []
    let subs = owned.filter { (try? scalar($0, address(kAudioObjectPropertyClass), AudioClassID(0))) == kAudioSubDeviceClassID }
    let drift = subs.compactMap { sub -> String? in
        let on = (try? scalar(sub, address(kAudioSubDevicePropertyDriftCompensation), UInt32(0))) ?? 0
        return on != 0 ? try? string(sub, kAudioDevicePropertyDeviceUID) : nil
    }
    print("    clock: \((main as String?) ?? "?")\tdrift: [\(drift.joined(separator: ", "))]")
}

let usage = """
usage: clara-audio start <capture device name>
       clara-audio stop <uid or name of the output to restore>
       clara-audio describe <capture device name>
       clara-audio list
"""

do {
    let args = Array(CommandLine.arguments.dropFirst())
    switch args.first {
    case "list" where args.count == 1: try list()
    case "start" where args.count == 2: try start(capture: args[1])
    case "stop" where args.count == 2: try stop(previous: args[1])
    case "describe" where args.count == 2: try describe(capture: args[1])
    default:
        FileHandle.standardError.write(Data((usage + "\n").utf8))
        exit(2)
    }
} catch let error as AudioError {
    FileHandle.standardError.write(Data("clara-audio: \(error.message)\n".utf8))
    exit(1)
}
