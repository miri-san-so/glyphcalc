// ctshape.swift - shape a string with Apple CoreText and print glyph names.
//
// Usage: ctshape <font.ttf> <text> [--features tag=value,tag=value] [--tracking points]
//
// Output format mirrors `hb-shape --no-positions --no-clusters`:
//   [name1|name2|...]   plus one "# run font=<postscript name> glyphs=<count>" line per CTRun
// so that font fallback (a run not using the test font) is visible.

import CoreText
import Foundation

/// Prints a message to stderr and terminates the process with a failure code.
/// - Parameter message: human readable error text.
func failWithMessage(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8) ?? Data())
    exit(1)
}

/// Loads a font file into a CTFont without registering it system-wide.
/// - Parameters:
///   - fontPath: absolute path of a .ttf/.otf file.
///   - pointSize: size used for the CTFont (irrelevant for glyph IDs).
///   - featureSettings: OpenType feature tag/value pairs to force on or off.
/// - Returns: the CTFont and the CGFont used to resolve glyph names.
func loadFont(fontPath: String, pointSize: CGFloat, featureSettings: [(String, Int)]) -> (CTFont, CGFont) {
    do {
        let fontData = try Data(contentsOf: URL(fileURLWithPath: fontPath))
        guard let fontDescriptor = CTFontManagerCreateFontDescriptorFromData(fontData as CFData) else {
            failWithMessage("could not create a font descriptor from \(fontPath)")
        }
        var finalDescriptor = fontDescriptor
        if !featureSettings.isEmpty {
            let settingDictionaries: [[String: Any]] = featureSettings.map { featurePair in
                [
                    kCTFontOpenTypeFeatureTag as String: featurePair.0,
                    kCTFontOpenTypeFeatureValue as String: featurePair.1,
                ]
            }
            let attributes: [String: Any] = [kCTFontFeatureSettingsAttribute as String: settingDictionaries]
            finalDescriptor = CTFontDescriptorCreateCopyWithAttributes(fontDescriptor, attributes as CFDictionary)
        }
        let coreTextFont = CTFontCreateWithFontDescriptor(finalDescriptor, pointSize, nil)
        guard let graphicsFont = CTFontCopyGraphicsFont(coreTextFont, nil) as CGFont? else {
            failWithMessage("could not obtain a CGFont")
        }
        return (coreTextFont, graphicsFont)
    } catch {
        failWithMessage("could not read \(fontPath): \(error)")
    }
}

/// Parses "--features calt=0,liga=1" style arguments into tag/value pairs.
/// - Parameter featureArgument: comma separated tag=value list.
/// - Returns: the parsed pairs (value defaults to 1 when omitted).
func parseFeatureArgument(_ featureArgument: String) -> [(String, Int)] {
    return featureArgument.split(separator: ",").map { featureToken in
        let tokenParts = featureToken.split(separator: "=")
        let featureTag = String(tokenParts.first ?? "")
        let featureValue = tokenParts.count > 1 ? Int(tokenParts[1]) ?? 1 : 1
        return (featureTag, featureValue)
    }
}

/// Shapes `text` with CoreText and returns per-run glyph names.
/// - Parameters:
///   - text: string to shape.
///   - coreTextFont: font applied to the whole string.
///   - graphicsFont: same font as CGFont, used for post-table glyph names.
///   - tracking: optional kCTTrackingAttribute value (nil = not set).
///   - colorSplitIndex: if set, text from this UTF-16 offset on gets a different foreground color.
/// - Returns: one (fontName, glyphNames) tuple per CTRun in visual order.
func shapeText(text: String, coreTextFont: CTFont, graphicsFont: CGFont, tracking: Double?, colorSplitIndex: Int?) -> [(String, [String])] {
    var stringAttributes: [NSAttributedString.Key: Any] = [
        NSAttributedString.Key(kCTFontAttributeName as String): coreTextFont,
    ]
    if let trackingValue = tracking {
        stringAttributes[NSAttributedString.Key(kCTTrackingAttributeName as String)] = trackingValue
    }
    let attributedText = NSMutableAttributedString(string: text, attributes: stringAttributes)
    if let splitIndex = colorSplitIndex, splitIndex < attributedText.length {
        let redColor = CGColor(red: 1, green: 0, blue: 0, alpha: 1)
        attributedText.addAttribute(
            NSAttributedString.Key(kCTForegroundColorAttributeName as String),
            value: redColor,
            range: NSRange(location: splitIndex, length: attributedText.length - splitIndex)
        )
    }
    let typesetLine = CTLineCreateWithAttributedString(attributedText as CFAttributedString)
    guard let glyphRuns = CTLineGetGlyphRuns(typesetLine) as? [CTRun] else {
        return []
    }
    var shapedRuns: [(String, [String])] = []
    for glyphRun in glyphRuns {
        let glyphCount = CTRunGetGlyphCount(glyphRun)
        var glyphIdentifiers = [CGGlyph](repeating: 0, count: glyphCount)
        CTRunGetGlyphs(glyphRun, CFRange(location: 0, length: glyphCount), &glyphIdentifiers)
        let runAttributes = CTRunGetAttributes(glyphRun) as NSDictionary
        let runFont = runAttributes[kCTFontAttributeName as String] as! CTFont
        let runFontName = CTFontCopyPostScriptName(runFont) as String
        let glyphNames = glyphIdentifiers.map { glyphIdentifier -> String in
            if let glyphName = graphicsFont.name(for: glyphIdentifier) {
                return glyphName as String
            }
            return "gid\(glyphIdentifier)"
        }
        shapedRuns.append((runFontName, glyphNames))
    }
    return shapedRuns
}

/// Collapses consecutive repeated names ("c|c|c") into "c*3" to keep long outputs readable.
/// - Parameter glyphNames: flat list of glyph names.
/// - Returns: run-length encoded, pipe separated string.
func runLengthEncode(_ glyphNames: [String]) -> String {
    var encodedParts: [String] = []
    var currentName: String? = nil
    var repeatCount = 0
    for glyphName in glyphNames {
        if glyphName == currentName {
            repeatCount += 1
        } else {
            if let previousName = currentName {
                encodedParts.append(repeatCount > 1 ? "\(previousName)*\(repeatCount)" : previousName)
            }
            currentName = glyphName
            repeatCount = 1
        }
    }
    if let previousName = currentName {
        encodedParts.append(repeatCount > 1 ? "\(previousName)*\(repeatCount)" : previousName)
    }
    return "[" + encodedParts.joined(separator: "|") + "]"
}

/// Entry point: parses argv, shapes, prints RLE glyph names and per-run font info.
func runMain() {
    let arguments = CommandLine.arguments
    if arguments.count < 3 {
        failWithMessage("usage: ctshape <font> <text> [--features tag=v,...] [--tracking value] [--repeat N]")
    }
    let fontPath = arguments[1]
    var text = arguments[2]
    var featureSettings: [(String, Int)] = []
    var trackingValue: Double? = nil
    var colorSplitIndex: Int? = nil
    var argumentIndex = 3
    while argumentIndex < arguments.count {
        let flag = arguments[argumentIndex]
        let flagValue = argumentIndex + 1 < arguments.count ? arguments[argumentIndex + 1] : ""
        switch flag {
        case "--features":
            featureSettings = parseFeatureArgument(flagValue)
        case "--split-color":
            colorSplitIndex = Int(flagValue)
        case "--tracking":
            trackingValue = Double(flagValue)
        case "--unescape":
            // Allows "a{120}b" shorthand expansion: letter{count}.
            text = expandRepeats(text)
            argumentIndex -= 1
        default:
            failWithMessage("unknown flag \(flag)")
        }
        argumentIndex += 2
    }
    let (coreTextFont, graphicsFont) = loadFont(fontPath: fontPath, pointSize: 100, featureSettings: featureSettings)
    let startTime = Date()
    let shapedRuns = shapeText(text: text, coreTextFont: coreTextFont, graphicsFont: graphicsFont, tracking: trackingValue, colorSplitIndex: colorSplitIndex)
    let elapsedMilliseconds = Date().timeIntervalSince(startTime) * 1000
    let allNames = shapedRuns.flatMap { shapedRun in shapedRun.1 }
    print(runLengthEncode(allNames))
    for (runFontName, runGlyphNames) in shapedRuns {
        print("# run font=\(runFontName) glyphs=\(runGlyphNames.count)")
    }
    print(String(format: "# total glyphs=%d time_ms=%.2f", allNames.count, elapsedMilliseconds))
}

/// Expands "x{N}" occurrences into N copies of x (single preceding character).
/// - Parameter compactText: text possibly containing repeat markers.
/// - Returns: expanded text.
func expandRepeats(_ compactText: String) -> String {
    var expandedText = ""
    var characters = Array(compactText)
    var characterIndex = 0
    while characterIndex < characters.count {
        let character = characters[characterIndex]
        if character == "{", let closeIndex = characters[characterIndex...].firstIndex(of: "}") {
            let countText = String(characters[(characterIndex + 1)..<closeIndex])
            if let repeatCount = Int(countText), let lastCharacter = expandedText.last {
                expandedText += String(repeating: String(lastCharacter), count: max(0, repeatCount - 1))
            }
            characterIndex = closeIndex + 1
            continue
        }
        expandedText.append(character)
        characterIndex += 1
    }
    characters.removeAll()
    return expandedText
}

runMain()
