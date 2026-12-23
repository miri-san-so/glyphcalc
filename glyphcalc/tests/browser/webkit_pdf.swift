// webkit_pdf.swift - print a local HTML file to PDF with the system WebKit (WKWebView.createPDF).
//
// Usage: webkit_pdf <input.html> <output.pdf>
//
// WKWebView prints through Quartz: the PDF has no ActualText, its ToUnicode data comes from the
// font cmap and post-table glyph names. The GlyphCalc PDF text-layer test (tests/test_pdf_text.py)
// extracts the text of the file this helper writes.

import AppKit
import WebKit

/// Error raised when the PDF cannot be produced.
struct PdfError: Error, CustomStringConvertible {
    let description: String
}

/// Loads one page, waits for the fonts, writes createPDF output and terminates the process.
final class PdfController: NSObject, WKNavigationDelegate {
    let pageURL: URL
    let outputPath: String
    let webView: WKWebView
    let hostWindow: NSWindow

    /// Creates the off-screen window and web view.
    /// - Parameters:
    ///   - pageURL: file URL of the page to load.
    ///   - outputPath: PDF destination.
    init(pageURL: URL, outputPath: String) {
        self.pageURL = pageURL
        self.outputPath = outputPath
        let viewFrame = NSRect(x: 0, y: 0, width: 900, height: 1600)
        self.webView = WKWebView(frame: viewFrame, configuration: WKWebViewConfiguration())
        self.hostWindow = NSWindow(contentRect: viewFrame, styleMask: [.borderless], backing: .buffered, defer: false)
        super.init()
        hostWindow.contentView = webView
        webView.navigationDelegate = self
    }

    /// Starts loading the page with read access to its folder.
    func start() {
        webView.loadFileURL(pageURL, allowingReadAccessTo: pageURL.deletingLastPathComponent())
    }

    /// Called when the main frame finished loading: waits for fonts, then creates the PDF.
    /// - Parameters:
    ///   - webView: the web view.
    ///   - navigation: the finished navigation.
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        webView.evaluateJavaScript("document.fonts.ready.then(() => true)") { _, _ in
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) {
                self.writePdf()
            }
        }
    }

    /// Called when the load failed: reports the error and exits non-zero.
    /// - Parameters:
    ///   - webView: the web view.
    ///   - navigation: the failed navigation.
    ///   - error: the load error.
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        FileHandle.standardError.write(Data("webkit_pdf: load failed: \(error)\n".utf8))
        exit(1)
    }

    /// Creates the PDF, writes it to disk and terminates the process.
    func writePdf() {
        webView.createPDF { result in
            do {
                switch result {
                case .success(let data):
                    try data.write(to: URL(fileURLWithPath: self.outputPath))
                    exit(0)
                case .failure(let error):
                    throw PdfError(description: "createPDF failed: \(error)")
                }
            } catch {
                FileHandle.standardError.write(Data("webkit_pdf: \(error)\n".utf8))
                exit(1)
            }
        }
    }
}

let arguments = CommandLine.arguments
if arguments.count < 3 {
    FileHandle.standardError.write(Data("usage: webkit_pdf <input.html> <output.pdf>\n".utf8))
    exit(64)
}
let application = NSApplication.shared
let controller = PdfController(pageURL: URL(fileURLWithPath: arguments[1]), outputPath: arguments[2])
controller.start()
DispatchQueue.main.asyncAfter(deadline: .now() + 60) {
    FileHandle.standardError.write(Data("webkit_pdf: timeout\n".utf8))
    exit(2)
}
application.run()
