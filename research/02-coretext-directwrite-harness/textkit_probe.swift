// textkit_probe.swift - checks GSUB application through AppKit TextKit 1 (NSLayoutManager),
// the stack used by TextEdit/NSTextView, for long paragraphs and multi-paragraph text.
import AppKit
import CoreText

/// Lays out `text` with TextKit 1 and returns run-length encoded glyph names.
/// - Parameters:
///   - text: string to lay out.
///   - fontPath: font file path.
///   - containerWidth: text container width in points (controls wrapping).
/// - Returns: compact glyph-name description.
func layoutWithTextKit(text: String, fontPath: String, containerWidth: CGFloat) -> String {
    let fontData = try! Data(contentsOf: URL(fileURLWithPath: fontPath))
    let fontDescriptor = CTFontManagerCreateFontDescriptorFromData(fontData as CFData)!
    let coreTextFont = CTFontCreateWithFontDescriptor(fontDescriptor, 10, nil)
    let graphicsFont = CTFontCopyGraphicsFont(coreTextFont, nil)
    let textStorage = NSTextStorage(string: text, attributes: [.font: coreTextFont as NSFont])
    let layoutManager = NSLayoutManager()
    let textContainer = NSTextContainer(size: NSSize(width: containerWidth, height: 1.0e7))
    layoutManager.addTextContainer(textContainer)
    textStorage.addLayoutManager(layoutManager)
    layoutManager.ensureLayout(for: textContainer)
    var glyphNames: [String] = []
    for glyphIndex in 0..<layoutManager.numberOfGlyphs {
        let glyphIdentifier = layoutManager.cgGlyph(at: glyphIndex)
        if layoutManager.propertyForGlyph(at: glyphIndex) == .null { continue }
        glyphNames.append((graphicsFont.name(for: glyphIdentifier) as String?) ?? "gid\(glyphIdentifier)")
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
    return "[" + encodedParts.joined(separator: "|") + "]"
}

let fontPath = CommandLine.arguments[1]
print("short paragraph:", layoutWithTextKit(text: String(repeating: "a", count: 100) + "b", fontPath: fontPath, containerWidth: 1.0e7))
print("12001-char paragraph:", layoutWithTextKit(text: String(repeating: "a", count: 12000) + "b", fontPath: fontPath, containerWidth: 1.0e7))
print("9001 + newline + 3001:", layoutWithTextKit(text: String(repeating: "a", count: 9000) + "b\n" + String(repeating: "a", count: 3000) + "b", fontPath: fontPath, containerWidth: 1.0e7))
print("3001 wrapped in 500pt:", layoutWithTextKit(text: String(repeating: "a", count: 3000) + "b", fontPath: fontPath, containerWidth: 500))
