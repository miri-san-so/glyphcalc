// ctlong.swift - RT4-B CoreText probe for long lines (own copy; does not use the shared ctbatch helper).
//
// Usage: ctlong <font.ttf> <cases.txt>
//   cases.txt: one case per line, the text written as space-separated hexadecimal code points.
// Prints per case: "<runs>\t<total glyphs>\t<ms>\t<name>=<string index>|..." where only visible result
// glyphs (names starting with "res" or "bead") are listed, so 100k-character lines stay small.

import CoreText
import Foundation

/// Prints a message to stderr and exits with a failure code.
/// - Parameter message: error text.
func failWithMessage(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8) ?? Data())
    exit(1)
}

/// Loads a font file into a CTFont without registering it.
/// - Parameter fontPath: path of the TTF.
/// - Returns: the CTFont and its CGFont (for glyph names).
func loadFont(fontPath: String) -> (CTFont, CGFont) {
    guard let fontData = try? Data(contentsOf: URL(fileURLWithPath: fontPath)),
          let descriptor = CTFontManagerCreateFontDescriptorFromData(fontData as CFData) else {
        failWithMessage("cannot load \(fontPath)")
    }
    let coreTextFont = CTFontCreateWithFontDescriptor(descriptor, 16, nil)
    guard let graphicsFont = CTFontCopyGraphicsFont(coreTextFont, nil) as CGFont? else {
        failWithMessage("no CGFont")
    }
    return (coreTextFont, graphicsFont)
}

/// Decodes one case line of hexadecimal code points into a String.
/// - Parameter line: space-separated hexadecimal code points.
/// - Returns: the text.
func decodeCase(_ line: Substring) -> String {
    var scalars = String.UnicodeScalarView()
    for token in line.split(separator: " ") {
        if let value = UInt32(token, radix: 16), let scalar = Unicode.Scalar(value) { scalars.append(scalar) }
    }
    return String(scalars)
}

/// Shapes one text as a single CTLine and prints the summary line.
/// - Parameters:
///   - text: the text.
///   - coreTextFont: the font.
///   - graphicsFont: the same font as CGFont.
func shapeAndPrint(text: String, coreTextFont: CTFont, graphicsFont: CGFont) {
    let attributes: [NSAttributedString.Key: Any] = [NSAttributedString.Key(kCTFontAttributeName as String): coreTextFont]
    let started = Date()
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: text, attributes: attributes))
    let runs = CTLineGetGlyphRuns(line) as! [CTRun]
    let elapsed = Date().timeIntervalSince(started) * 1000
    var total = 0
    var pieces: [String] = []
    for run in runs {
        let count = CTRunGetGlyphCount(run)
        total += count
        var glyphs = [CGGlyph](repeating: 0, count: count)
        var indices = [CFIndex](repeating: 0, count: count)
        CTRunGetGlyphs(run, CFRange(location: 0, length: 0), &glyphs)
        CTRunGetStringIndices(run, CFRange(location: 0, length: 0), &indices)
        for position in 0..<count {
            let name = (graphicsFont.name(for: glyphs[position]) as String?) ?? "gid\(glyphs[position])"
            if name.hasPrefix("res") || name.hasPrefix("bead") { pieces.append("\(name)=\(indices[position])") }
        }
    }
    print("\(runs.count)\t\(total)\t\(String(format: "%.1f", elapsed))\t\(pieces.joined(separator: "|"))")
}

let arguments = CommandLine.arguments
if arguments.count < 3 { failWithMessage("usage: ctlong FONT CASES") }
let (coreTextFont, graphicsFont) = loadFont(fontPath: arguments[1])
guard let casesText = try? String(contentsOfFile: arguments[2], encoding: .utf8) else { failWithMessage("cannot read cases") }
for caseLine in casesText.split(separator: "\n", omittingEmptySubsequences: false) where !caseLine.isEmpty {
    autoreleasepool { shapeAndPrint(text: decodeCase(caseLine), coreTextFont: coreTextFont, graphicsFont: graphicsFont) }
}
