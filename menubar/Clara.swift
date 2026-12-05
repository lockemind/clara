// Clara.app — the menu bar item: shows whether a call is being recorded and starts, stops, imports
// and summarises calls by running `clara`. A shell over the CLI: it reads `clara status --json` and
// `clara summarize --json` (ARCHITECTURE §4.4.2) and holds no rules of its own. The recorder it
// starts is its child, so it gets this app's microphone permission (no launchd job, unlike SwiftBar).
//
// `--probe <action> …` runs one action without the menu and prints what the menu would show and
// which dialogs it would open, answering them from the command line; for tests (menubar/build.sh).
import AppKit
import ServiceManagement
import SwiftUI

// MARK: - The JSON contract

struct Status: Decodable {
    struct Session: Decodable { let name: String?; let title: String?; let elapsed_seconds: Int? }
    struct Warning: Decodable { let code: String; let message: String }
    struct Config: Decodable { let calls_dir: String; let summary: String?; let cloud_label: String? }
    let state: String?
    let session: Session?
    let warnings: [Warning]?
    let pending: Int?
    let failed: Int?
    let transcribing: Bool?
    let config: Config?
    let version: String?
    let error: String?
}

struct SummarizeResult: Decodable {
    let outcome: String
    let reason: String?
    let message: String?
}

// MARK: - Running clara

/// Where Clara's code is: written by `clara setup` into the bundle before signing, so a Homebrew
/// install and an install.sh one each run their own `clara`.
func claraAppDir() -> String {
    if let dir = ProcessInfo.processInfo.environment["CLARA_APP_DIR"], !dir.isEmpty { return dir }
    if let url = Bundle.main.url(forResource: "clara-app-dir", withExtension: nil),
       let dir = try? String(contentsOf: url, encoding: .utf8).trimmingCharacters(in: .whitespacesAndNewlines),
       !dir.isEmpty { return dir }
    return NSString(string: "~/.local/share/clara").expandingTildeInPath
}

struct Output { let code: Int32; let out: String; let err: String }

/// Runs `clara <args>` and waits. Apps start with a bare PATH; clara needs Homebrew's tools.
func clara(_ args: [String]) -> Output {
    let dir = claraAppDir()
    let p = Process()
    p.executableURL = URL(fileURLWithPath: dir + "/clara")
    p.arguments = args
    var env = ProcessInfo.processInfo.environment
    let home = NSHomeDirectory()
    env["PATH"] = "/opt/homebrew/bin:\(home)/.local/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    env["CLARA_APP_DIR"] = dir
    p.environment = env
    let out = Pipe(), err = Pipe()
    p.standardOutput = out; p.standardError = err
    do { try p.run() } catch { return Output(code: 127, out: "", err: "Clara couldn't run \(dir)/clara: \(error.localizedDescription)") }
    let o = out.fileHandleForReading.readDataToEndOfFile(), e = err.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    return Output(code: p.terminationStatus, out: String(decoding: o, as: UTF8.self), err: String(decoding: e, as: UTF8.self))
}

func message(_ r: Output) -> String {
    let text = (r.err + r.out).trimmingCharacters(in: .whitespacesAndNewlines)
    return text.isEmpty ? "clara exited with status \(r.code)" : text
}

// MARK: - What the menu shows (pure, so --probe can print it)

struct Mode { let flag: String; let value: String; let label: String }

func modes(_ s: Status) -> [Mode] {
    let cloud = s.config?.cloud_label ?? "cloud"
    return [Mode(flag: "--cloud", value: "cloud", label: "Cloud summary (\(cloud))"),
            Mode(flag: "--private", value: "local", label: "Private summary (on this Mac)"),
            Mode(flag: "--no-summary", value: "off", label: "No summary")]
}

func modeTitle(_ m: Mode, _ s: Status) -> String {
    m.label + ((s.config?.summary ?? "off") == m.value ? " — default" : "") + "…"
}

/// The menu bar text: ◯ idle, ● elapsed while recording, ⚠ after a crash or when status fails.
func barText(_ s: Status?) -> String {
    guard let s, s.error == nil, let state = s.state else { return "⚠" }
    switch state {
    case "recording":
        let t = s.session?.elapsed_seconds ?? 0
        return String(format: "● %dm%02ds", t / 60, t % 60)
    case "idle": return "◯"
    default: return "⚠"
    }
}

func infoLines(_ s: Status) -> [String] {
    var lines = (s.warnings ?? []).map(\.message)
    let pending = s.pending ?? 0, failed = s.failed ?? 0
    if pending > 0 {
        lines.append("\(pending) recording\(pending == 1 ? "" : "s") \(s.transcribing == true ? "in" : "waiting for") transcription")
    }
    if failed > 0 { lines.append("\(failed) failed: retry with clara process") }
    return lines
}

func stopTitle(_ s: Status) -> String? {
    switch s.state { case "recording": return "Stop recording"; case "interrupted": return "Stop and transcribe"; default: return nil }
}

// MARK: - Dialogs (real ones, or answered from the command line in --probe)

protocol Prompter {
    func title() -> String?                       // nil: cancelled
    func confirm(_ text: String, _ button: String) -> Bool
    func alert(_ text: String)
    func pick(audio: Bool, from: String?) -> [String]
}

/// AppKit dialogs must run on the main thread; actions run in the background (clara takes
/// seconds), so each dialog hops to the main thread and waits for the answer.
func onMain<T>(_ work: () -> T) -> T { Thread.isMainThread ? work() : DispatchQueue.main.sync(execute: work) }

final class Dialogs: Prompter, @unchecked Sendable {
    private func front() { NSApp.activate() }
    func title() -> String? { onMain { askTitle() } }
    func confirm(_ text: String, _ button: String) -> Bool { onMain { askConfirm(text, button) } }
    func alert(_ text: String) { onMain { showAlert(text) } }
    func pick(audio: Bool, from: String?) -> [String] { onMain { askPick(audio: audio, from: from) } }

    private func askTitle() -> String? {
        front()
        let a = NSAlert(); a.messageText = "Call title:"; a.addButton(withTitle: "Start"); a.addButton(withTitle: "Cancel")
        let field = NSTextField(frame: NSRect(x: 0, y: 0, width: 280, height: 24)); a.accessoryView = field
        a.window.initialFirstResponder = field
        return a.runModal() == .alertFirstButtonReturn ? field.stringValue : nil
    }
    private func askConfirm(_ text: String, _ button: String) -> Bool {
        front()
        let a = NSAlert(); a.messageText = text
        a.addButton(withTitle: "Cancel"); a.addButton(withTitle: button)   // Cancel first: Enter cancels
        return a.runModal() == .alertSecondButtonReturn
    }
    private func showAlert(_ text: String) {
        front(); let a = NSAlert(); a.messageText = "Clara"; a.informativeText = text; a.alertStyle = .warning; a.runModal()
    }
    private func askPick(audio: Bool, from: String?) -> [String] {
        front()
        let p = NSOpenPanel()
        p.allowsMultipleSelection = audio
        p.allowedContentTypes = audio ? [.audio] : [.init(filenameExtension: "md")!, .plainText]
        p.message = audio ? "Recordings to transcribe:" : "Call to summarize:"
        if let from { p.directoryURL = URL(fileURLWithPath: from) }
        return p.runModal() == .OK ? p.urls.map(\.path) : []
    }
}

/// --probe answers: each dialog takes the next word (title text, "yes"/"no", picked paths) and prints what it showed.
final class Scripted: Prompter {
    var answers: [String]
    init(_ answers: [String]) { self.answers = answers }
    private func next() -> String { answers.isEmpty ? "" : answers.removeFirst() }
    func title() -> String? { let a = next(); print("dialog: Call title: → \(a)"); return a == "cancel" ? nil : a }
    func confirm(_ text: String, _ button: String) -> Bool {
        let a = next(); print("dialog: \(text) [Cancel / \(button)] → \(a)"); return a == "yes"
    }
    func alert(_ text: String) { print("alert: \(text)") }
    func pick(audio: Bool, from: String?) -> [String] { let a = next(); print("picker → \(a)"); return a.isEmpty ? [] : [a] }
}

// MARK: - Actions

struct Actions: @unchecked Sendable {
    let ui: Prompter

    func start(_ flag: String) {
        guard let title = ui.title() else { return }
        let r = clara(["start"] + (title.isEmpty ? [] : [title]) + [flag])
        if r.code != 0 { ui.alert(message(r)) }
    }

    func stop() {
        let r = clara(["stop"])
        if r.code != 0 { ui.alert(message(r)) }
    }

    func importRecordings() {
        let files = ui.pick(audio: true, from: nil)
        guard !files.isEmpty else { return }
        let r = clara(["import"] + files)
        if r.code != 0 { ui.alert(message(r)) }
    }

    /// The checks live in `clara summarize`: an existing summary and a cloud slot without consent
    /// come back as outcomes, which become dialogs that re-run it with the flag they add.
    func summarize(_ flag: String, callsDir: String?, cloudLabel: String?) {
        guard let file = ui.pick(audio: false, from: callsDir).first else { return }
        var flags = [flag, "--background", "--json"]
        while true {
            let r = clara(["summarize", file] + flags)
            guard let res = try? JSONDecoder().decode(SummarizeResult.self, from: Data(r.out.utf8)) else {
                ui.alert(message(r)); return
            }
            switch res.outcome {
            case "written", "started": return
            case "exists":
                let call = URL(fileURLWithPath: file).deletingPathExtension().lastPathComponent
                guard ui.confirm("\(call) already has a summary. Replace it?", "Replace") else { return }
                flags.append("--overwrite")
            case "consent_needed":
                // The JSON reason leaves the destination out (ARCHITECTURE §4.4.2): name it here.
                let reason = res.reason.map { $0 + " " } ?? ""
                guard ui.confirm("\(reason)Send it to \(cloudLabel ?? "the cloud provider") anyway?", "Send anyway") else { return }
                flags.append("--allow-cloud")
            default:
                ui.alert(res.message ?? message(r)); return
            }
        }
    }
}

// MARK: - The menu

func readStatus() -> Status? {
    let r = clara(["status", "--json"])
    if let s = try? JSONDecoder().decode(Status.self, from: Data(r.out.utf8)) { return s }
    return Status(state: nil, session: nil, warnings: nil, pending: nil, failed: nil, transcribing: nil,
                  config: nil, version: nil, error: message(r))
}

@MainActor
final class Model: ObservableObject {
    @Published var status: Status?
    @Published var startsAtLogin = SMAppService.mainApp.status == .enabled
    private var timer: Timer?
    let actions = Actions(ui: Dialogs())

    init() {
        // The first run turns on start at login; after that the toggle is the user's.
        if !UserDefaults.standard.bool(forKey: "loginItemChosen") {
            try? SMAppService.mainApp.register()
            UserDefaults.standard.set(true, forKey: "loginItemChosen")
            startsAtLogin = SMAppService.mainApp.status == .enabled
        }
        refresh()
        timer = Timer.scheduledTimer(withTimeInterval: 5, repeats: true) { _ in Task { @MainActor in self.refresh() } }
    }

    func refresh() {
        Task.detached { let s = readStatus(); await MainActor.run { self.status = s } }
    }

    /// Runs an action off the main thread (clara can take seconds), then refreshes.
    func run(_ work: @escaping @Sendable (Actions) -> Void) {
        let actions = self.actions
        DispatchQueue.global(qos: .userInitiated).async {
            work(actions)
            DispatchQueue.main.async { self.refresh() }
        }
    }

    func setLogin(_ on: Bool) {
        do { if on { try SMAppService.mainApp.register() } else { try SMAppService.mainApp.unregister() } }
        catch { actions.ui.alert("Couldn't change Start at login: \(error.localizedDescription)") }
        startsAtLogin = SMAppService.mainApp.status == .enabled
    }
}

struct MenuContent: View {
    @ObservedObject var model: Model

    var body: some View {
        if let s = model.status, s.error == nil {
            if let stop = stopTitle(s) {
                Button(stop) { model.run { $0.stop() } }
            } else {
                Menu("Start") {
                    ForEach(modes(s), id: \.flag) { m in
                        Button(modeTitle(m, s)) { model.run { $0.start(m.flag) } }
                    }
                }
            }
            ForEach(infoLines(s), id: \.self) { Text($0) }
            Divider()
            Button("Import recordings…") { model.run { $0.importRecordings() } }
            Menu("Summarize a call") {
                Button("\(modes(s)[0].label)…") { model.run { $0.summarize("--cloud", callsDir: s.config?.calls_dir, cloudLabel: s.config?.cloud_label) } }
                Button("\(modes(s)[1].label)…") { model.run { $0.summarize("--private", callsDir: s.config?.calls_dir, cloudLabel: s.config?.cloud_label) } }
            }
            Button("Open Calls folder") {
                if let dir = s.config?.calls_dir { NSWorkspace.shared.open(URL(fileURLWithPath: dir)) }
            }
            Divider()
            Toggle("Start at login", isOn: Binding(get: { model.startsAtLogin }, set: { model.setLogin($0) }))
            if let v = s.version { Text(v) }
        } else {
            Text(model.status?.error ?? "Reading Clara's status…")
        }
        Button("Quit Clara") { NSApp.terminate(nil) }
    }
}

@main
struct ClaraApp: App {
    @StateObject private var model = Model()

    init() {
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "--probe") { probe(Array(args[(i + 1)...])); exit(0) }
    }

    var body: some Scene {
        MenuBarExtra {
            MenuContent(model: model)
        } label: {
            let text = barText(model.status)
            Text(text).foregroundStyle(text.hasPrefix("●") ? Color.red : Color.primary)
        }
        .menuBarExtraStyle(.menu)
    }
}

// MARK: - --probe

/// `--probe menu` prints the menu; `--probe start|stop|import|summarize …` runs one action with
/// scripted dialog answers. Exits without showing anything.
func probe(_ args: [String]) {
    let action = args.first ?? "menu", rest = Array(args.dropFirst())
    let s = readStatus()
    switch action {
    case "menu":
        print("bar: \(barText(s))")
        guard let s, s.error == nil else { print("error: \(s?.error ?? "?")"); return }
        if let stop = stopTitle(s) { print("item: \(stop)") } else { modes(s).forEach { print("start: \(modeTitle($0, s))") } }
        infoLines(s).forEach { print("info: \($0)") }
        print("summarize: \(modes(s)[0].label)… / \(modes(s)[1].label)…")
        if let v = s.version { print("version: \(v)") }
    case "start": Actions(ui: Scripted(Array(rest.dropFirst()))).start(rest.first ?? "--no-summary")
    case "stop": Actions(ui: Scripted(rest)).stop()
    case "import": Actions(ui: Scripted(rest)).importRecordings()
    case "summarize": Actions(ui: Scripted(Array(rest.dropFirst()))).summarize(rest.first ?? "--private", callsDir: s?.config?.calls_dir, cloudLabel: s?.config?.cloud_label)
    default: print("usage: Clara --probe menu | start FLAG TITLE | stop | import FILE | summarize FLAG FILE [yes|no…]")
    }
}
