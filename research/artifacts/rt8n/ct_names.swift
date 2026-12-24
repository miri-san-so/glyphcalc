// ct_names.swift - RT8-N attack 3: CoreText / TextKit views of a GlyphCalc font's glyph names.
//
// Usage: ct_names <font.ttf> <out-prefix>
//
// For one font file it prints JSON with:
//   - registration with CTFontManager (process scope) and the font's PostScript name;
//   - CTFontGetGlyphWithName / CGFont.getGlyphWithGlyphName for shared names ("uni0020", "uni0031", "space");
//   - CGFont.name(for:) for the glyphs a shaped line produces;
//   - TextKit (NSTextView, NSLayoutManager): the glyphs of "129+871=", the copied plain string and RTF from a
//     private pasteboard, the accessibility value of the text view, and a TextKit PDF (dataWithPDF, the
//     TextEdit/Pages "Export as PDF" path) whose PDFKit text is reported.

import AppKit
import CoreText
import PDFKit

/// Error raised by this tool.
struct ToolError: Error, CustomStringConvertible {
    let description: String
}

/// Returns the glyph names CGFont reports for the glyphs TextKit laid out for a string.
/// - Parameters:
///   - text: the string to lay out.
///   - font: the NSFont to use.
/// - Returns: (glyph IDs, glyph names, copied plain text, copied RTF text, accessibility value, PDF text).
func textKitReport(text: String, font: NSFont, pdfPath: String) throws -> [String: Any] {
    do {
        let frame = NSRect(x: 0, y: 0, width: 2400, height: 200)
        let textView = NSTextView(frame: frame)
        textView.isRichText = true
        textView.font = font
        textView.string = text
        textView.textStorage?.addAttribute(.font, value: font, range: NSRange(location: 0, length: (text as NSString).length))
        guard let layoutManager = textView.layoutManager, let container = textView.textContainer else {
            throw ToolError(description: "no layout manager")
        }
        layoutManager.ensureLayout(for: container)
        var glyphIds: [Int] = []
        var glyphNames: [String] = []
        let cgFont = CTFontCopyGraphicsFont(font as CTFont, nil)
        for glyphIndex in 0..<layoutManager.numberOfGlyphs {
            let glyph = layoutManager.cgGlyph(at: glyphIndex)
            glyphIds.append(Int(glyph))
            glyphNames.append((cgFont.name(for: glyph) as String?) ?? "<nil>")
        }
        textView.setSelectedRange(NSRange(location: 0, length: (text as NSString).length))
        let pasteboard = NSPasteboard(name: NSPasteboard.Name("rt8n-\(ProcessInfo.processInfo.processIdentifier)"))
        pasteboard.clearContents()
        _ = textView.writeSelection(to: pasteboard, types: [.string, .rtf])
        let copiedPlain = pasteboard.string(forType: .string) ?? "<nil>"
        var copiedRtf = "<nil>"
        if let rtfData = pasteboard.data(forType: .rtf),
           let attributed = NSAttributedString(rtf: rtfData, documentAttributes: nil) {
            copiedRtf = attributed.string
        }
        pasteboard.releaseGlobally()
        let accessibilityValue = (textView.accessibilityValue() as? String) ?? "<nil>"
        let pdfData = textView.dataWithPDF(inside: textView.bounds)
        try pdfData.write(to: URL(fileURLWithPath: pdfPath))
        let pdfText = PDFDocument(data: pdfData)?.string ?? "<nil>"
        return ["text": text, "glyph_ids": glyphIds, "glyph_names": glyphNames, "copied_plain": copiedPlain,
                "copied_rtf": copiedRtf, "accessibility_value": accessibilityValue, "textkit_pdf_text": pdfText]
    } catch {
        throw ToolError(description: "textKitReport(\(text)) failed: \(error)")
    }
}

/// Runs every probe and prints one JSON object.
func main() throws {
    do {
        let arguments = CommandLine.arguments
        guard arguments.count >= 3 else {
            throw ToolError(description: "usage: ct_names <font.ttf> <out-prefix>")
        }
        let fontURL = URL(fileURLWithPath: arguments[1])
        let outPrefix = arguments[2]
        var registerError: Unmanaged<CFError>?
        let registered = CTFontManagerRegisterFontsForURL(fontURL as CFURL, .process, &registerError)
        let registerMessage = registerError.map { String(describing: $0.takeRetainedValue()) } ?? "none"
        guard let descriptors = CTFontManagerCreateFontDescriptorsFromURL(fontURL as CFURL) as? [CTFontDescriptor],
              let descriptor = descriptors.first else {
            throw ToolError(description: "no descriptors")
        }
        let ctFont = CTFontCreateWithFontDescriptor(descriptor, 28, nil)
        let cgFont = CTFontCopyGraphicsFont(ctFont, nil)
        var byName: [String: Int] = [:]
        for probe in ["space", "uni0020", "uni0031", "one", "uni0030", "uni002E", "uni003D", "uni0020.underbar", "uni0020#1"] {
            byName["CTFontGetGlyphWithName(\(probe))"] = Int(CTFontGetGlyphWithName(ctFont, probe as CFString))
            byName["CGFont.getGlyphWithGlyphName(\(probe))"] = Int(cgFont.getGlyphWithGlyphName(name: probe as CFString))
        }
        var namesById: [String] = []
        for glyphId in 0..<min(cgFont.numberOfGlyphs, 4005) {
            namesById.append((cgFont.name(for: CGGlyph(glyphId)) as String?) ?? "<nil>")
        }
        let distinctNames = Set(namesById).count
        let nsFont = ctFont as NSFont
        var lines: [[String: Any]] = []
        for (index, text) in ["129+871=", "The bill was 129+871= dollars.", "=129+871=", "10/3=", "1/97=", "1.5+2.25="].enumerated() {
            lines.append(try textKitReport(text: text, font: nsFont, pdfPath: "\(outPrefix)-textkit-\(index).pdf"))
        }
        let report: [String: Any] = [
            "font": fontURL.path, "registered_process_scope": registered, "register_error": registerMessage,
            "postscript_name": (CTFontCopyPostScriptName(ctFont) as String), "glyph_count": cgFont.numberOfGlyphs,
            "distinct_cgfont_names": distinctNames, "name_lookups": byName, "textkit": lines,
        ]
        let data = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
        FileHandle.standardOutput.write(data)
        FileHandle.standardOutput.write(Data("\n".utf8))
        CTFontManagerUnregisterFontsForURL(fontURL as CFURL, .process, nil)
    } catch {
        throw ToolError(description: "main failed: \(error)")
    }
}

do {
    _ = NSApplication.shared
    try main()
} catch {
    FileHandle.standardError.write(Data("ct_names: \(error)\n".utf8))
    exit(1)
}
