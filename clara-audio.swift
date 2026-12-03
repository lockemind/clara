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

// MARK: - Commands

/// A transport type's four-character code, e.g. "bltn" (built-in), "usb ", "blue", "grup" (aggregate).
func fourCC(_ value: UInt32) -> String {
    let bytes = [24, 16, 8, 0].map { UInt8((value >> $0) & 0xff) }
    return bytes.allSatisfy({ $0 >= 32 && $0 < 127 }) ? String(decoding: bytes, as: UTF8.self) : String(value)
}

// Temporary debug command for task 1.1: one output per line, tab-separated, "*" on the current one.
func list() throws {
    let current = try defaultOutput().uid
    for d in try outputDevices() {
        let mark = d.uid == current ? "*" : " "
        let subs = d.subdeviceUIDs.isEmpty ? "" : "\t[" + d.subdeviceUIDs.joined(separator: ", ") + "]"
        print("\(mark) \(d.name)\t\(d.uid)\t\(fourCC(d.transport))\(subs)")
    }
}

let usage = "usage: clara-audio list"

do {
    let args = Array(CommandLine.arguments.dropFirst())
    switch args.first {
    case "list" where args.count == 1: try list()
    default:
        FileHandle.standardError.write(Data((usage + "\n").utf8))
        exit(2)
    }
} catch let error as AudioError {
    FileHandle.standardError.write(Data("clara-audio: \(error.message)\n".utf8))
    exit(1)
}
