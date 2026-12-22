// unbounded_probe.swift - checks whether kCTTypesetterOptionAllowUnboundedLayout lifts
// CoreText's ~10240-character shaping cutoff, and whether CTFramesetter shapes per paragraph.
import CoreText
import Foundation

/// Loads a font file as a CTFont without registering it.
/// - Parameter fontPath: absolute path of the font.
/// - Returns: CTFont at 100 pt.
func loadTestFont(fontPath: String) -> CTFont {
    let fontData = try! Data(contentsOf: URL(fileURLWithPath: fontPath))
    let fontDescriptor = CTFontManagerCreateFontDescriptorFromData(fontData as CFData)!
    return CTFontCreateWithFontDescriptor(fontDescriptor, 100, nil)
}

/// Returns glyph names of all runs in a list of lines, run-length encoded.
/// - Parameters:
///   - typesetLines: CTLines to inspect.
///   - graphicsFont: CGFont for post-table names.
/// - Returns: compact description string.
func describeLines(_ typesetLines: [CTLine], graphicsFont: CGFont) -> String {
    var glyphNames: [String] = []
    for typesetLine in typesetLines {
        for glyphRun in (CTLineGetGlyphRuns(typesetLine) as! [CTRun]) {
            let glyphCount = CTRunGetGlyphCount(glyphRun)
            var glyphIdentifiers = [CGGlyph](repeating: 0, count: glyphCount)
            CTRunGetGlyphs(glyphRun, CFRange(location: 0, length: glyphCount), &glyphIdentifiers)
            glyphNames += glyphIdentifiers.map { glyphIdentifier in (graphicsFont.name(for: glyphIdentifier) as String?) ?? "?" }
        }
    }
    var encodedParts: [String] = []
    var previousName = ""
    var repeatCount = 0
    for glyphName in glyphNames + ["<end>"] {
        if glyphName == previousName { repeatCount += 1; continue }
        if repeatCount > 0 { encodedParts.append(repeatCount > 1 ? "\(previousName)*\(repeatCount)" : previousName) }
        previousName = glyphName
        repeatCount = 1
    }
    return "lines=\(typesetLines.count) [" + encodedParts.joined(separator: "|") + "]"
}

let fontPath = CommandLine.arguments[1]
let testFont = loadTestFont(fontPath: fontPath)
let graphicsFont = CTFontCopyGraphicsFont(testFont, nil)
let fontAttributes: [NSAttributedString.Key: Any] = [NSAttributedString.Key(kCTFontAttributeName as String): testFont]
let longText = NSAttributedString(string: String(repeating: "a", count: 12000) + "b", attributes: fontAttributes)

let boundedTypesetter = CTTypesetterCreateWithAttributedString(longText as CFAttributedString)
let boundedLine = CTTypesetterCreateLine(boundedTypesetter, CFRange(location: 0, length: 0))
print("default typesetter 12001 chars:", describeLines([boundedLine], graphicsFont: graphicsFont))

let unboundedOptions = [kCTTypesetterOptionAllowUnboundedLayout: kCFBooleanTrue] as CFDictionary
let unboundedTypesetter = CTTypesetterCreateWithAttributedStringAndOptions(longText as CFAttributedString, unboundedOptions)!
let unboundedLine = CTTypesetterCreateLine(unboundedTypesetter, CFRange(location: 0, length: 0))
print("AllowUnboundedLayout 12001 chars:", describeLines([unboundedLine], graphicsFont: graphicsFont))

let twoParagraphs = NSAttributedString(string: String(repeating: "a", count: 9000) + "b\n" + String(repeating: "a", count: 3000) + "b", attributes: fontAttributes)
let framesetter = CTFramesetterCreateWithAttributedString(twoParagraphs as CFAttributedString)
let framePath = CGPath(rect: CGRect(x: 0, y: 0, width: 1.0e9, height: 1.0e7), transform: nil)
let textFrame = CTFramesetterCreateFrame(framesetter, CFRange(location: 0, length: 0), framePath, nil)
print("framesetter 2 paragraphs 9001+3001:", describeLines(CTFrameGetLines(textFrame) as! [CTLine], graphicsFont: graphicsFont))

let wrapText = NSAttributedString(string: String(repeating: "a", count: 3000) + "b", attributes: fontAttributes)
let wrapFramesetter = CTFramesetterCreateWithAttributedString(wrapText as CFAttributedString)
let narrowPath = CGPath(rect: CGRect(x: 0, y: 0, width: 5000, height: 1.0e9), transform: nil)
let wrapFrame = CTFramesetterCreateFrame(wrapFramesetter, CFRange(location: 0, length: 0), narrowPath, nil)
print("framesetter wrapped 3001 chars (narrow):", describeLines(CTFrameGetLines(wrapFrame) as! [CTLine], graphicsFont: graphicsFont))
