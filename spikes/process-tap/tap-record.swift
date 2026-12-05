// tap-record — phase 5 spike: record the mic and everything the Mac plays, through a Core Audio
// process tap, into SESSION/me.wav and SESSION/others.wav (the layout record.py writes).
// No BlackHole, no output switching. Not part of Clara yet; see
// docs/initiatives/2026-12-05-process-tap-spike.md.
//
// Build: swiftc -O spikes/process-tap/tap-record.swift -o <dir>/tap-record
// Usage: tap-record SESSION [MIC]   MIC = an input device's UID or exact name, "default" (the
//        system input, the default) or "none" (call audio only). Stops on SIGINT or SIGTERM.
//
// One private aggregate holds the mic (its clock) and a global tap of every process's output,
// with drift correction on the tap, so both tracks share one clock and come out the same length.
// Gaps in the callbacks' sample times are counted, so a dropped buffer shows up in the report.
import AudioToolbox
import CoreAudio
import Foundation

struct SpikeError: Error { let message: String }

func address(_ selector: AudioObjectPropertySelector,
             _ scope: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal) -> AudioObjectPropertyAddress {
    AudioObjectPropertyAddress(mSelector: selector, mScope: scope, mElement: kAudioObjectPropertyElementMain)
}

func check(_ status: OSStatus, _ what: String) throws {
    guard status == noErr else { throw SpikeError(message: "\(what) failed (OSStatus \(status))") }
}

func scalar<T: BitwiseCopyable>(_ object: AudioObjectID, _ addr: AudioObjectPropertyAddress, _ initial: T) throws -> T {
    var addr = addr, value = initial, size = UInt32(MemoryLayout<T>.size)
    try check(AudioObjectGetPropertyData(object, &addr, 0, nil, &size, &value), "reading property \(addr.mSelector)")
    return value
}

func array<T: BitwiseCopyable>(_ object: AudioObjectID, _ addr: AudioObjectPropertyAddress, _ zero: T) throws -> [T] {
    var addr = addr, size: UInt32 = 0
    try check(AudioObjectGetPropertyDataSize(object, &addr, 0, nil, &size), "sizing property \(addr.mSelector)")
    var values = [T](repeating: zero, count: Int(size) / MemoryLayout<T>.stride)
    try check(AudioObjectGetPropertyData(object, &addr, 0, nil, &size, &values), "reading property \(addr.mSelector)")
    return values
}

func string(_ object: AudioObjectID, _ selector: AudioObjectPropertySelector) -> String {
    var addr = address(selector), value: Unmanaged<CFString>?, size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
    guard AudioObjectGetPropertyData(object, &addr, 0, nil, &size, &value) == noErr else { return "" }
    return (value?.takeRetainedValue() as String?) ?? ""
}

func inputChannels(_ object: AudioObjectID) -> Int {
    var addr = address(kAudioDevicePropertyStreamConfiguration, kAudioObjectPropertyScopeInput), size: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(object, &addr, 0, nil, &size) == noErr, size > 0 else { return 0 }
    let raw = UnsafeMutableRawPointer.allocate(byteCount: Int(size), alignment: MemoryLayout<AudioBufferList>.alignment)
    defer { raw.deallocate() }
    guard AudioObjectGetPropertyData(object, &addr, 0, nil, &size, raw) == noErr else { return 0 }
    return UnsafeMutableAudioBufferListPointer(raw.assumingMemoryBound(to: AudioBufferList.self))
        .reduce(0) { $0 + Int($1.mNumberChannels) }
}

/// The input device MIC names: "default", a UID, or an exact name.
func micDevice(_ spec: String) throws -> AudioObjectID {
    let system = AudioObjectID(kAudioObjectSystemObject)
    if spec == "default" {
        return try scalar(system, address(kAudioHardwarePropertyDefaultInputDevice), AudioObjectID(0))
    }
    let ids = try array(system, address(kAudioHardwarePropertyDevices), AudioObjectID(0)).filter { inputChannels($0) > 0 }
    let found = ids.filter { string($0, kAudioDevicePropertyDeviceUID) == spec || string($0, kAudioObjectPropertyName) == spec }
    guard found.count == 1 else { throw SpikeError(message: "\(found.count) input devices match \"\(spec)\"") }
    return found[0]
}

// MARK: - WAV

/// Mono 16-bit PCM, sizes patched on close. Written only from the writer queue.
final class WavWriter {
    let handle: FileHandle
    var frames = 0
    let rate: Int

    init(_ path: String, rate: Int) throws {
        guard FileManager.default.createFile(atPath: path, contents: nil),
              let handle = FileHandle(forWritingAtPath: path) else { throw SpikeError(message: "can't write \(path)") }
        self.handle = handle
        self.rate = rate
        handle.write(header(dataBytes: 0))
    }

    func header(dataBytes: Int) -> Data {
        var d = Data()
        func u32(_ v: Int) { withUnsafeBytes(of: UInt32(v).littleEndian) { d.append(contentsOf: $0) } }
        func u16(_ v: Int) { withUnsafeBytes(of: UInt16(v).littleEndian) { d.append(contentsOf: $0) } }
        d.append(contentsOf: Array("RIFF".utf8)); u32(36 + dataBytes); d.append(contentsOf: Array("WAVE".utf8))
        d.append(contentsOf: Array("fmt ".utf8)); u32(16); u16(1); u16(1); u32(rate); u32(rate * 2); u16(2); u16(16)
        d.append(contentsOf: Array("data".utf8)); u32(dataBytes)
        return d
    }

    func append(_ mono: [Float]) {
        var pcm = Data(capacity: mono.count * 2)
        for s in mono {
            let v = Int16(max(-1, min(1, s)) * 32767)
            withUnsafeBytes(of: v.littleEndian) { pcm.append(contentsOf: $0) }
        }
        handle.write(pcm)
        frames += mono.count
    }

    func close() {
        handle.seek(toFileOffset: 0)
        handle.write(header(dataBytes: frames * 2))
        handle.closeFile()
    }
}

// MARK: - Tap and aggregate

/// Mono mix of one interleaved Float32 buffer.
func mono(_ buffer: AudioBuffer) -> [Float] {
    let ch = Int(max(1, buffer.mNumberChannels))
    guard let data = buffer.mData else { return [] }
    let n = Int(buffer.mDataByteSize) / 4 / ch
    let f = data.assumingMemoryBound(to: Float.self)
    return (0..<n).map { i in
        var sum: Float = 0
        for c in 0..<ch { sum += f[i * ch + c] }
        return sum / Float(ch)
    }
}

func run() throws {
    let args = CommandLine.arguments
    guard args.count >= 2 else { throw SpikeError(message: "usage: tap-record SESSION [MIC|default|none]") }
    let session = args[1], micSpec = args.count > 2 ? args[2] : "default"
    let mic: AudioObjectID? = micSpec == "none" ? nil : try micDevice(micSpec)

    let tapDesc = CATapDescription(stereoGlobalTapButExcludeProcesses: [])
    tapDesc.uuid = UUID()
    tapDesc.name = "Clara tap spike"
    tapDesc.isPrivate = true
    tapDesc.muteBehavior = .unmuted
    var tap = AudioObjectID(kAudioObjectUnknown)
    try check(AudioHardwareCreateProcessTap(tapDesc, &tap), "creating the process tap")
    defer { AudioHardwareDestroyProcessTap(tap) }

    // Without a mic, the aggregate still needs a real clock: the system output.
    let system = AudioObjectID(kAudioObjectSystemObject)
    let clock = try mic ?? scalar(system, address(kAudioHardwarePropertyDefaultOutputDevice), AudioObjectID(0))
    let clockUID = string(clock, kAudioDevicePropertyDeviceUID)
    let description: [String: Any] = [
        kAudioAggregateDeviceNameKey: "Clara Tap Spike",
        kAudioAggregateDeviceUIDKey: "com.clara.tap-spike.\(UUID().uuidString)",
        kAudioAggregateDeviceMainSubDeviceKey: clockUID,
        kAudioAggregateDeviceIsPrivateKey: true,
        kAudioAggregateDeviceIsStackedKey: false,
        kAudioAggregateDeviceTapAutoStartKey: true,
        kAudioAggregateDeviceSubDeviceListKey: [[kAudioSubDeviceUIDKey: clockUID]],
        kAudioAggregateDeviceTapListKey: [[kAudioSubTapUIDKey: tapDesc.uuid.uuidString,
                                           kAudioSubTapDriftCompensationKey: true]],
    ]
    var aggregate = AudioObjectID(kAudioObjectUnknown)
    try check(AudioHardwareCreateAggregateDevice(description as CFDictionary, &aggregate), "creating the aggregate")
    defer { AudioHardwareDestroyAggregateDevice(aggregate) }

    let rate = Int(try scalar(aggregate, address(kAudioDevicePropertyNominalSampleRate), Float64(0)))
    let tapFormat = try scalar(tap, address(kAudioTapPropertyFormat), AudioStreamBasicDescription())
    FileHandle.standardError.write("""
        clock: \(string(clock, kAudioObjectPropertyName)) (\(clockUID)) @ \(rate) Hz
        tap format: \(tapFormat.mSampleRate) Hz, \(tapFormat.mChannelsPerFrame) ch
        aggregate input channels: \(inputChannels(aggregate))\n
        """.data(using: .utf8)!)

    let me = mic == nil ? nil : try WavWriter("\(session)/me.wav", rate: rate)
    let others = try WavWriter("\(session)/others.wav", rate: rate)
    let writer = DispatchQueue(label: "writer")
    var expected: Float64 = -1, gaps = 0, gapFrames: Float64 = 0, callbacks = 0, layout = ""

    var proc: AudioDeviceIOProcID?
    try check(AudioDeviceCreateIOProcIDWithBlock(&proc, aggregate, nil) { _, input, inTime, _, _ in
        let buffers = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: input))
        let t = inTime.pointee.mSampleTime
        // Take copies here; the buffers are only valid during the callback.
        let parts = buffers.map { mono($0) }
        let channelsPerBuffer = buffers.map { Int($0.mNumberChannels) }
        writer.async {
            callbacks += 1
            if layout.isEmpty { layout = channelsPerBuffer.map(String.init).joined(separator: "+") }
            let frames = Float64(parts.last?.count ?? 0)
            if expected >= 0 && abs(t - expected) > 0.5 { gaps += 1; gapFrames += t - expected }
            expected = t + frames
            // The mic's stream comes first, the tap's last (checked with a tone; see the initiative).
            if let me, parts.count > 1 { me.append(parts[0]) }
            if let last = parts.last { others.append(last) }
        }
    }, "creating the IO proc")
    try check(AudioDeviceStart(aggregate, proc), "starting the aggregate")
    FileHandle.standardError.write("recording\n".data(using: .utf8)!)

    // Stop on SIGINT/SIGTERM: handled on the main queue, then the run loop ends.
    signal(SIGINT, SIG_IGN); signal(SIGTERM, SIG_IGN)
    var sources: [DispatchSourceSignal] = []
    for sig in [SIGINT, SIGTERM] {
        let s = DispatchSource.makeSignalSource(signal: sig, queue: .main)
        s.setEventHandler { CFRunLoopStop(CFRunLoopGetMain()) }
        s.resume()
        sources.append(s)
    }
    CFRunLoopRun()

    AudioDeviceStop(aggregate, proc)
    AudioDeviceDestroyIOProcID(aggregate, proc!)
    writer.sync {
        me?.close(); others.close()
        let report = """
            callbacks \(callbacks), buffers per callback \(layout)
            others.wav \(others.frames) frames (\(String(format: "%.2f", Double(others.frames) / Double(rate))) s)
            me.wav \(me?.frames ?? 0) frames
            sample-time gaps \(gaps) (\(Int(gapFrames)) frames)\n
            """
        FileHandle.standardError.write(report.data(using: .utf8)!)
        try? report.write(toFile: "\(session)/tap-report.txt", atomically: true, encoding: .utf8)
    }
}

do { try run() } catch let e as SpikeError {
    FileHandle.standardError.write("tap-record: \(e.message)\n".data(using: .utf8)!)
    exit(1)
}
