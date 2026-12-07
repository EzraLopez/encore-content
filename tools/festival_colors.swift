// festival_colors.swift: give each festival the colours of its own logo
// (Ezra, Dec 7, 2026, of Tahoe Live's magenta-and-cyan neon beside its green
// card: "Why are the colors in the Tahoe live festival card so different from
// the color festivals? Audit our coloring algorithm. And now that we fetch
// festival logos and poster we should be able to more accurately color them").
// Without an `accentColor` the apps hash the id into a hue, which is how Tahoe
// Live came out green.
//
// The grouping and scoring are tools/artist_colors.swift's (steps 1-2 of its
// rule), applied to the logo in v2/logos. tools/festival_colors.py is the same
// rule in Python, for machines without AppKit; keep the three in step.
// 1. The logo, averaged down to 48 x 48 by area, is grouped into 6 colours (k-means, 12 rounds,
//    starting from evenly spaced pixels).
// 2. Each group's score is share^0.6 x chroma, with skin (hue 5-45 degrees,
//    saturation under 0.75) at a quarter and paper white or deep shadow
//    (lightness over 0.85 or under 0.08) at a fifth.
// 3. `accentColor` is the brand colour as it is, not a readable version of it
//    (the apps darken it where text sits): the best group with chroma over
//    0.05 and over 3% of the logo, its own hue, saturation held between 0.35
//    and 0.9 and lightness between 0.25 and 0.7 (away from near-white and
//    near-black only).
// 4. `accentColor2` is the next telling group at least 25 degrees away in hue
//    (chroma over 0.06, over 4% of the logo), held the same way (saturation
//    0.3-0.9); else the accent scaled by 0.62.
// 5. A logo with no real colour (black and white) gets a deep neutral leaning
//    the way its darkest large group leans: HSL(h, 8%, 24%) and
//    HSL(h, 6%, 12%), never a random hue; a darkest group with no hue of its
//    own (chroma under 0.02: pure black) gives plain grey, not hsl's red 0.
// 6. A hand-picked `accentColor` stays (people read those off the logo); only
//    `accentColor2` is found, the best telling group at least 25 degrees from
//    that accent, else the accent scaled by 0.62.
// 7. Festivals with the same `websiteUrl` host or the same logo file (two
//    weekends, two editions of one event) share their colours: the first of
//    them with a hand-picked accent, else the first by id, decides.
//
//   swift tools/festival_colors.swift [--only ID ...] > /tmp/festival-colours.json
//   python3 tools/apply_festival_colors.py /tmp/festival-colours.json
//
// Output: {"id": {"accentColor": "#RRGGBB" (absent when kept), "accentColor2":
// "#RRGGBB", "source": "logo" | "kept" | "neutral", "sharedWith": "id"?}, ...}
import AppKit
import Foundation

let args = CommandLine.arguments
let only = args.firstIndex(of: "--only").map { Set(args[($0 + 1)...].prefix { !$0.hasPrefix("--") }) }
let path = "v2/config.json"
let logosDir = URL(fileURLWithPath: "v2/logos")
let data = try Data(contentsOf: URL(fileURLWithPath: path))
let root = try JSONSerialization.jsonObject(with: data) as! [String: Any]
let festivals = root["festivals"] as? [[String: Any]] ?? []

struct RGB { var r, g, b: Double }

func hsl(_ c: RGB) -> (h: Double, s: Double, l: Double) {
    let mx = max(c.r, c.g, c.b), mn = min(c.r, c.g, c.b), l = (mx + mn) / 2
    guard mx != mn else { return (0, 0, l) }
    let d = mx - mn
    let s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn)
    var h: Double
    if mx == c.r { h = (c.g - c.b) / d + (c.g < c.b ? 6 : 0) } else if mx == c.g { h = (c.b - c.r) / d + 2 } else { h = (c.r - c.g) / d + 4 }
    return (h * 60, s, l)
}

func fromHSL(_ h: Double, _ s: Double, _ l: Double) -> RGB {
    let c = (1 - abs(2 * l - 1)) * s, x = c * (1 - abs((h / 60).truncatingRemainder(dividingBy: 2) - 1)), m = l - c / 2
    let (r, g, b): (Double, Double, Double)
    switch h {
    case ..<60: (r, g, b) = (c, x, 0)
    case ..<120: (r, g, b) = (x, c, 0)
    case ..<180: (r, g, b) = (0, c, x)
    case ..<240: (r, g, b) = (0, x, c)
    case ..<300: (r, g, b) = (x, 0, c)
    default: (r, g, b) = (c, 0, x)
    }
    return RGB(r: r + m, g: g + m, b: b + m)
}

func chroma(_ c: RGB) -> Double { let (_, s, l) = hsl(c); return s * (1 - abs(2 * l - 1)) }
func linear(_ v: Double) -> Double { v <= 0.04045 ? v / 12.92 : pow((v + 0.055) / 1.055, 2.4) }
func luminance(_ c: RGB) -> Double { 0.2126 * linear(c.r) + 0.7152 * linear(c.g) + 0.0722 * linear(c.b) }
func scaled(_ c: RGB, _ f: Double) -> RGB { RGB(r: c.r * f, g: c.g * f, b: c.b * f) }
func hex(_ c: RGB) -> String {
    func byte(_ v: Double) -> Int { Int((min(max(v, 0), 1) * 255).rounded()) }
    return String(format: "#%02X%02X%02X", byte(c.r), byte(c.g), byte(c.b))
}
func parseHex(_ s: String) -> RGB? {
    guard s.count == 7, s.hasPrefix("#"), let v = UInt32(s.dropFirst(), radix: 16) else { return nil }
    return RGB(r: Double((v >> 16) & 0xFF) / 255, g: Double((v >> 8) & 0xFF) / 255, b: Double(v & 0xFF) / 255)
}
func hueDistance(_ a: Double, _ b: Double) -> Double { min(abs(a - b), 360 - abs(a - b)) }

/// The logo at its own size, then averaged down to 48 x 48 by area (each
/// output pixel the weighted mean of the source pixels it covers). Logos are
/// flat colour with hard edges, where AppKit's and Pillow's resamplers
/// disagree; doing it by hand keeps this tool and festival_colors.py equal.
func pixels(_ url: URL) -> [RGB]? {
    guard let data = try? Data(contentsOf: url), let image = NSImage(data: data),
          let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else { return nil }
    let w = cg.width, h = cg.height
    var px = [UInt8](repeating: 0, count: w * h * 4)
    guard let ctx = CGContext(data: &px, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                              space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
    // A transparent logo sits on black, as the Python tool composites it.
    ctx.setFillColor(CGColor(red: 0, green: 0, blue: 0, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.draw(cg, in: CGRect(x: 0, y: 0, width: w, height: h))
    let full = stride(from: 0, to: px.count, by: 4).map { RGB(r: Double(px[$0]) / 255, g: Double(px[$0 + 1]) / 255, b: Double(px[$0 + 2]) / 255) }
    return areaAverage(full, width: w, height: h, side: 48)
}

/// Source index ranges and weights for each of `side` output cells over `n`.
func areaWeights(_ n: Int, _ side: Int) -> [[(Int, Double)]] {
    (0..<side).map { o in
        let a = Double(o) * Double(n) / Double(side), b = Double(o + 1) * Double(n) / Double(side)
        return (Int(a.rounded(.down))..<min(n, Int(b.rounded(.up)))).map { i in
            (i, min(b, Double(i + 1)) - max(a, Double(i)))
        }.filter { $0.1 > 0 }
    }
}

func areaAverage(_ full: [RGB], width: Int, height: Int, side: Int) -> [RGB] {
    let xs = areaWeights(width, side), ys = areaWeights(height, side)
    var out: [RGB] = []
    for wy in ys {
        for wx in xs {
            var r = 0.0, g = 0.0, b = 0.0, total = 0.0
            for (y, fy) in wy {
                for (x, fx) in wx {
                    let p = full[y * width + x], f = fx * fy
                    r += p.r * f; g += p.g * f; b += p.b * f; total += f
                }
            }
            out.append(RGB(r: r / total, g: g / total, b: b / total))
        }
    }
    return out
}

/// The brand colour as it is: saturation held in [floor, 0.9], lightness in
/// [0.25, 0.7]. Not darkened for white text: the apps do that where text sits.
func asBrand(_ c: RGB, satFloor: Double) -> RGB {
    let (h, s, l) = hsl(c)
    return fromHSL(h, min(max(s, satFloor), 0.9), min(max(l, 0.25), 0.7))
}

struct Groups {
    let centers: [RGB]
    let share: [Double]
    let ranked: [Int]

    /// artist_colors.swift's grouping and scoring, unchanged.
    init(_ px: [RGB]) {
        let k = 6
        var centers = (0..<k).map { px[($0 * px.count) / k + px.count / (2 * k)] }
        var assign = [Int](repeating: 0, count: px.count)
        for _ in 0..<12 {
            for (i, p) in px.enumerated() {
                var best = 0, bestDistance = Double.infinity
                for (j, c) in centers.enumerated() {
                    let d = pow(p.r - c.r, 2) + pow(p.g - c.g, 2) + pow(p.b - c.b, 2)
                    if d < bestDistance { bestDistance = d; best = j }
                }
                assign[i] = best
            }
            for j in 0..<k {
                let members = px.indices.filter { assign[$0] == j }
                guard !members.isEmpty else { continue }
                let n = Double(members.count)
                centers[j] = RGB(r: members.map { px[$0].r }.reduce(0, +) / n,
                                 g: members.map { px[$0].g }.reduce(0, +) / n,
                                 b: members.map { px[$0].b }.reduce(0, +) / n)
            }
        }
        let share = (0..<k).map { j in Double(assign.filter { $0 == j }.count) / Double(px.count) }
        func score(_ j: Int) -> Double {
            let (h, s, l) = hsl(centers[j])
            var c = s * (1 - abs(2 * l - 1))
            if h >= 5 && h <= 45 && s < 0.75 { c *= 0.25 }
            if l > 0.85 || l < 0.08 { c *= 0.2 }
            return pow(share[j], 0.6) * c
        }
        self.centers = centers
        self.share = share
        self.ranked = (0..<k).sorted { score($0) != score($1) ? score($0) > score($1) : $0 < $1 }
    }

    var hasColour: Bool { chroma(centers[ranked[0]]) > 0.05 && share[ranked[0]] > 0.03 }

    /// The best telling group at least 25 degrees from `hue`, skipping `except`.
    func second(awayFrom hue: Double, except: Int? = nil) -> Int? {
        ranked.first { j in
            j != except && hueDistance(hsl(centers[j]).h, hue) > 25 && chroma(centers[j]) > 0.06 && share[j] > 0.04
        }
    }

    func neutral() -> (RGB, RGB) {
        let bySize = centers.indices.sorted { share[$0] != share[$1] ? share[$0] > share[$1] : $0 < $1 }
        let darkest = bySize.prefix(3).min { luminance(centers[$0]) < luminance(centers[$1]) } ?? bySize[0]
        let (h, _, _) = hsl(centers[darkest])
        // Pure black has no hue (hsl says 0, red): it leans nowhere.
        let lean = chroma(centers[darkest]) < 0.02 ? 0.0 : 1.0
        return (fromHSL(h, 0.08 * lean, 0.24), fromHSL(h, 0.06 * lean, 0.12))
    }
}

/// (accentColor or nil when kept, accentColor2, source)
func colours(logo: [RGB], kept: RGB?) -> (RGB?, RGB, String) {
    let groups = Groups(logo)
    if let kept {
        let hue = hsl(kept).h
        let other = groups.hasColour ? groups.second(awayFrom: hue) : nil
        return (nil, other.map { asBrand(groups.centers[$0], satFloor: 0.3) } ?? scaled(kept, 0.62), "kept")
    }
    guard groups.hasColour else {
        let (a, b) = groups.neutral()
        return (a, b, "neutral")
    }
    let first = groups.ranked[0]
    let accent = asBrand(groups.centers[first], satFloor: 0.35)
    let other = groups.second(awayFrom: hsl(groups.centers[first]).h, except: first)
    return (accent, other.map { asBrand(groups.centers[$0], satFloor: 0.3) } ?? scaled(accent, 0.62), "logo")
}

func siteHost(_ f: [String: Any]) -> String? {
    guard let raw = (f["websiteUrl"] as? String)?.lowercased(), let host = URL(string: raw)?.host else { return nil }
    return host.hasPrefix("www.") ? String(host.dropFirst(4)) : host
}
func logoFile(_ f: [String: Any]) -> String? { (f["logoUrl"] as? String).map { ($0 as NSString).lastPathComponent } }

// Festivals sharing a host or a logo file are one family (union-find).
let ids = festivals.compactMap { $0["id"] as? String }
var byId: [String: [String: Any]] = [:]
for f in festivals { if let id = f["id"] as? String { byId[id] = f } }
var parent = Dictionary(uniqueKeysWithValues: ids.map { ($0, $0) })
func find(_ x: String) -> String { var x = x; while parent[x]! != x { x = parent[x]! }; return x }
var firstWith: [String: String] = [:]
for id in ids {
    let f = byId[id]!
    for key in [siteHost(f).map { "host:" + $0 }, logoFile(f).map { "logo:" + $0 }].compactMap({ $0 }) {
        if let other = firstWith[key] { parent[find(id)] = find(other) } else { firstWith[key] = id }
    }
}
var families: [String: [String]] = [:]
for id in ids { families[find(id), default: []].append(id) }

var cache: [String: [RGB]] = [:]
func logoPixels(_ f: [String: Any]) -> [RGB]? {
    guard let file = logoFile(f) else { return nil }
    if let hit = cache[file] { return hit }
    let local = logosDir.appendingPathComponent(file)
    let url = FileManager.default.fileExists(atPath: local.path) ? local : URL(string: f["logoUrl"] as! String)!
    let px = pixels(url)
    cache[file] = px
    return px
}

var out: [String: Any] = [:]
var counts: [String: Int] = [:]
for members in families.values {
    let sorted = members.sorted()
    let keptMember = sorted.first { byId[$0]?["accentColor"] as? String != nil }
    let lead = keptMember ?? sorted[0]
    for id in sorted where only?.contains(id) ?? true {
        let f = byId[id]!
        let own = (f["accentColor"] as? String).flatMap(parseHex)
        // A hand-picked accent of its own stays; else the family's lead decides.
        let decider = own != nil ? id : lead
        let deciderKept = (byId[decider]!["accentColor"] as? String).flatMap(parseHex)
        guard let px = logoPixels(byId[decider]!) ?? logoPixels(f) else {
            FileHandle.standardError.write("could not read the logo for \(id)\n".data(using: .utf8)!)
            continue
        }
        let (accent, accent2, source) = colours(logo: px, kept: deciderKept)
        var entry: [String: Any] = ["accentColor2": hex(accent2), "source": source]
        if own == nil { entry["accentColor"] = hex(accent ?? deciderKept!) }
        if decider != id { entry["sharedWith"] = decider }
        out[id] = entry
        counts[source, default: 0] += 1
    }
}
let json = try JSONSerialization.data(withJSONObject: out, options: [.sortedKeys, .prettyPrinted])
FileHandle.standardOutput.write(json)
FileHandle.standardOutput.write("\n".data(using: .utf8)!)
FileHandle.standardError.write("logo \(counts["logo"] ?? 0) · kept \(counts["kept"] ?? 0) · neutral \(counts["neutral"] ?? 0)\n".data(using: .utf8)!)
