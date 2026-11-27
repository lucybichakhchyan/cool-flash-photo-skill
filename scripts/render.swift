// Opens one photo with macOS's own engine and writes it as 16 bit RGB for look.py.
// RAW files (Sony .ARW and any camera macOS supports) open at the given exposure in stops;
// -2.5 keeps highlight detail, and look.py brings the brightness back up.
// JPG, HEIC and PNG open as they are (the exposure value is ignored for them).
// The photo is turned upright from the camera's rotation tag.
// Usage: render <photo> <out.bin> <stops>
import Foundation
import CoreImage

let a = CommandLine.arguments
let inURL = URL(fileURLWithPath: a[1]); let outURL = URL(fileURLWithPath: a[2])
let ev = Float(a.count > 3 ? a[3] : "0") ?? 0
var img: CIImage? = nil
let plain = ["jpg", "jpeg", "heic", "heif", "png", "tif", "tiff"].contains(inURL.pathExtension.lowercased())
if !plain, let f = CIRAWFilter(imageURL: inURL) {
  f.exposure = ev
  f.boostAmount = 0.0
  f.isLensCorrectionEnabled = true
  img = f.outputImage
} else {
  img = CIImage(contentsOf: inURL, options: [.applyOrientationProperty: true])
}
guard let image = img else { print("cannot open \(a[1])"); exit(1) }
let ctx = CIContext(options: [.workingFormat: CIFormat.RGBAh])
let cs = CGColorSpace(name: CGColorSpace.sRGB)!
let e = image.extent
let w = Int(e.width), h = Int(e.height)
var buf = [UInt16](repeating: 0, count: w * h * 4)
buf.withUnsafeMutableBytes { p in
  ctx.render(image, toBitmap: p.baseAddress!, rowBytes: w * 8, bounds: e, format: .RGBA16, colorSpace: cs)
}
var hdr = [UInt32(w), UInt32(h)]
var data = Data(bytes: &hdr, count: 8)
buf.withUnsafeBytes { data.append(contentsOf: $0) }
try data.write(to: outURL)
