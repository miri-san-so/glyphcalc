// ctbatch.swift - shape many lines with Apple CoreText and print glyph names with clusters.
//
// Usage: ctbatch <font.ttf> <lines.txt>
//
// For every input line prints one output line in hb-shape style:
//   [name=cluster|name=cluster|...]
// where cluster is the UTF-16 string index of the glyph's source character. Glyphs that come
// from a fallback font (characters GlyphCalc does not contain) are printed as ".notdef" so the
// test harness shows their source character, exactly as for HarfBuzz.

import CoreText
import Foundation

/// Error raised when the font or the input cannot be loaded.
struct BatchShapeError: Error, CustomStringConvertible {
    let description: String
}

/// Writes a message to stderr and exits with status 1.
/// - Parameter message: human readable error text.
func failWithMessage(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8) ?? Data())
    exit(1)
}

/// Loads a font file into a CTFont without registering it system-wide.
/// - Parameter fontPath: path of a .ttf file.
/// - Returns: the CTFont, the CGFont used for glyph names, and its PostScript name.
func loadFont(fontPath: String) throws -> (CTFont, CGFont, String) {
    do {
        let fontData = try Data(contentsOf: URL(fileURLWithPath: fontPath))
        guard let fontDescriptor = CTFontManagerCreateFontDescriptorFromData(fontData as CFData) else {
            throw BatchShapeError(description: "cannot create a font descriptor from \(fontPath)")
        }
        let coreTextFont = CTFontCreateWithFontDescriptor(fontDescriptor, 48, nil)
        let graphicsFont = CTFontCopyGraphicsFont(coreTextFont, nil)
        let postScriptName = CTFontCopyPostScriptName(coreTextFont) as String
        return (coreTextFont, graphicsFont, postScriptName)
    } catch {
        throw BatchShapeError(description: "loadFont(\(fontPath)) failed: \(error)")
    }
}

/// True when glyphs are to be printed by ID (GLYPHCALC_GLYPH_IDS set).
let printGlyphIds = ProcessInfo.processInfo.environment["GLYPHCALC_GLYPH_IDS"] != nil

/// Shapes one line and returns "name=cluster" items in visual order.
/// - Parameters:
///   - lineText: the text to shape.
///   - coreTextFont: GlyphCalc as a CTFont.
///   - graphicsFont: the same font as CGFont (glyph names).
///   - postScriptName: GlyphCalc's PostScript name, to recognise fallback runs.
/// - Returns: the glyph items of the whole line.
func shapeLine(lineText: String, coreTextFont: CTFont, graphicsFont: CGFont, postScriptName: String) throws -> [String] {
    do {
        let attributes: [NSAttributedString.Key: Any] = [
            NSAttributedString.Key(kCTFontAttributeName as String): coreTextFont,
        ]
        let attributedText = NSAttributedString(string: lineText, attributes: attributes)
        let typesetLine = CTLineCreateWithAttributedString(attributedText as CFAttributedString)
        guard let glyphRuns = CTLineGetGlyphRuns(typesetLine) as? [CTRun] else {
            throw BatchShapeError(description: "no glyph runs for \(lineText)")
        }
        var glyphItems: [String] = []
        for glyphRun in glyphRuns {
            let glyphCount = CTRunGetGlyphCount(glyphRun)
            var glyphIdentifiers = [CGGlyph](repeating: 0, count: glyphCount)
            var stringIndices = [CFIndex](repeating: 0, count: glyphCount)
            CTRunGetGlyphs(glyphRun, CFRange(location: 0, length: glyphCount), &glyphIdentifiers)
            CTRunGetStringIndices(glyphRun, CFRange(location: 0, length: glyphCount), &stringIndices)
            let runAttributes = CTRunGetAttributes(glyphRun) as NSDictionary
            let runFontObject = runAttributes[kCTFontAttributeName as String]
            let runFontName = runFontObject.map { CTFontCopyPostScriptName($0 as! CTFont) as String } ?? ""
            let isGlyphCalcRun = runFontName == postScriptName
            for glyphIndex in 0..<glyphCount {
                let glyphName: String
                if isGlyphCalcRun {
                    // GLYPHCALC_GLYPH_IDS set: print gid<N> (fonts with shared or no post names, v3-size B).
                    glyphName = printGlyphIds ? "gid\(glyphIdentifiers[glyphIndex])"
                        : ((graphicsFont.name(for: glyphIdentifiers[glyphIndex]) as String?) ?? "gid\(glyphIdentifiers[glyphIndex])")
                } else {
                    glyphName = ".notdef"
                }
                glyphItems.append("\(glyphName)=\(stringIndices[glyphIndex])")
            }
        }
        return glyphItems
    } catch {
        throw BatchShapeError(description: "shapeLine failed: \(error)")
    }
}

/// Entry point: shapes every line of the input file and prints one result line per input line.
func runMain() {
    do {
        let arguments = CommandLine.arguments
        if arguments.count < 3 {
            failWithMessage("usage: ctbatch <font.ttf> <lines.txt>")
        }
        let (coreTextFont, graphicsFont, postScriptName) = try loadFont(fontPath: arguments[1])
        let inputText = try String(contentsOfFile: arguments[2], encoding: .utf8)
        var outputLines: [String] = []
        for lineText in inputText.split(separator: "\n", omittingEmptySubsequences: false) {
            if lineText.isEmpty {
                continue
            }
            let glyphItems = try shapeLine(lineText: String(lineText), coreTextFont: coreTextFont,
                                           graphicsFont: graphicsFont, postScriptName: postScriptName)
            outputLines.append("[" + glyphItems.joined(separator: "|") + "]")
        }
        print(outputLines.joined(separator: "\n"))
    } catch {
        failWithMessage("ctbatch failed: \(error)")
    }
}

runMain()
