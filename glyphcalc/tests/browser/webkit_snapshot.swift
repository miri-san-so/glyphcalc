// webkit_snapshot.swift - render a URL with the system WebKit (the engine Safari uses) and save a PNG.
//
// Usage: webkit_snapshot <url> <output.png> [width] [height] [settle-seconds]
//
// Uses an off-screen WKWebView, so it needs no Screen Recording permission and never touches the
// user's Safari windows. After the page loads it waits for document.fonts.ready plus a settle
// delay, prints document.title (the GlyphCalc test page puts its PASS/FAIL summary there) and
// writes the snapshot.

import AppKit
import WebKit

/// Error raised when the snapshot cannot be produced.
struct SnapshotError: Error, CustomStringConvertible {
    let description: String
}

/// Loads one page, snapshots it and terminates the process.
final class SnapshotController: NSObject, WKNavigationDelegate {
    let pageURL: URL
    let outputPath: String
    let settleSeconds: Double
    let webView: WKWebView
    let hostWindow: NSWindow

    /// Creates the off-screen window and web view.
    /// - Parameters:
    ///   - pageURL: page to load.
    ///   - outputPath: PNG destination.
    ///   - viewSize: viewport size in points.
    ///   - settleSeconds: extra wait after fonts are ready.
    init(pageURL: URL, outputPath: String, viewSize: NSSize, settleSeconds: Double) {
        self.pageURL = pageURL
        self.outputPath = outputPath
        self.settleSeconds = settleSeconds
        let viewFrame = NSRect(origin: .zero, size: viewSize)
        self.webView = WKWebView(frame: viewFrame, configuration: WKWebViewConfiguration())
        self.hostWindow = NSWindow(contentRect: viewFrame, styleMask: [.borderless], backing: .buffered, defer: false)
        super.init()
        hostWindow.contentView = webView
        webView.navigationDelegate = self
    }

    /// Starts loading the page.
    func start() {
        webView.load(URLRequest(url: pageURL))
    }

    /// Called when the main frame finished loading: waits for fonts, then snapshots.
    /// - Parameters:
    ///   - webView: the web view.
    ///   - navigation: the finished navigation.
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        webView.evaluateJavaScript("document.fonts.ready.then(() => true)") { _, _ in
            DispatchQueue.main.asyncAfter(deadline: .now() + self.settleSeconds) {
                self.takeSnapshot()
            }
        }
    }

    /// Called when loading fails.
    /// - Parameters:
    ///   - webView: the web view.
    ///   - navigation: the failed navigation.
    ///   - error: the failure.
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        finish(withError: SnapshotError(description: "navigation failed: \(error)"))
    }

    /// Called when the provisional load fails (for example, the server is not running).
    /// - Parameters:
    ///   - webView: the web view.
    ///   - navigation: the failed navigation.
    ///   - error: the failure.
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        finish(withError: SnapshotError(description: "provisional navigation failed: \(error)"))
    }

    /// Prints the page title, writes the PNG and exits.
    func takeSnapshot() {
        webView.evaluateJavaScript("document.title") { titleValue, _ in
            print("title: \((titleValue as? String) ?? "")")
            self.webView.takeSnapshot(with: WKSnapshotConfiguration()) { snapshotImage, snapshotError in
                do {
                    guard let image = snapshotImage else {
                        throw SnapshotError(description: "snapshot failed: \(String(describing: snapshotError))")
                    }
                    guard let tiffData = image.tiffRepresentation,
                          let bitmap = NSBitmapImageRep(data: tiffData),
                          let pngData = bitmap.representation(using: .png, properties: [:]) else {
                        throw SnapshotError(description: "PNG encoding failed")
                    }
                    try pngData.write(to: URL(fileURLWithPath: self.outputPath))
                    print("wrote \(self.outputPath)")
                    exit(0)
                } catch {
                    self.finish(withError: error)
                }
            }
        }
    }

    /// Reports an error and exits with status 1.
    /// - Parameter error: what went wrong.
    func finish(withError error: Error) {
        FileHandle.standardError.write("webkit_snapshot: \(error)\n".data(using: .utf8) ?? Data())
        exit(1)
    }
}

/// Parses the arguments, starts the controller and runs the main loop.
func runMain() {
    let arguments = CommandLine.arguments
    guard arguments.count >= 3, let pageURL = URL(string: arguments[1]) else {
        FileHandle.standardError.write("usage: webkit_snapshot <url> <output.png> [width] [height] [settle]\n".data(using: .utf8) ?? Data())
        exit(2)
    }
    let viewWidth = arguments.count > 3 ? Double(arguments[3]) ?? 1300 : 1300
    let viewHeight = arguments.count > 4 ? Double(arguments[4]) ?? 1300 : 1300
    let settleSeconds = arguments.count > 5 ? Double(arguments[5]) ?? 1.5 : 1.5
    let application = NSApplication.shared
    application.setActivationPolicy(.prohibited)
    let controller = SnapshotController(pageURL: pageURL, outputPath: arguments[2],
                                        viewSize: NSSize(width: viewWidth, height: viewHeight),
                                        settleSeconds: settleSeconds)
    controller.start()
    DispatchQueue.main.asyncAfter(deadline: .now() + 60) {
        controller.finish(withError: SnapshotError(description: "timed out after 60 s"))
    }
    application.run()
}

runMain()
