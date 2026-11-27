import Foundation
import Vision
import CoreImage

// Reads each image and prints one JSON line: horizon angle, faces, salient areas, quality score.
func box(_ r: CGRect) -> [Double] { [Double(r.minX), Double(1 - r.maxY), Double(r.width), Double(r.height)] }

for path in CommandLine.arguments.dropFirst() {
  let url = URL(fileURLWithPath: path)
  let handler = VNImageRequestHandler(url: url, options: [:])
  let horizon = VNDetectHorizonRequest()
  let faces = VNDetectFaceRectanglesRequest()
  let attention = VNGenerateAttentionBasedSaliencyImageRequest()
  let aesthetics = VNCalculateImageAestheticsScoresRequest()
  try? handler.perform([horizon, faces, attention, aesthetics])
  var out: [String: Any] = ["file": url.lastPathComponent]
  if let h = horizon.results?.first { out["horizon_deg"] = Double(h.angle) * 180 / .pi }
  out["faces"] = (faces.results ?? []).map { box($0.boundingBox) }
  if let s = attention.results?.first { out["salient"] = (s.salientObjects ?? []).map { box($0.boundingBox) } }
  if let a = aesthetics.results?.first { out["score"] = Double(a.overallScore); out["utility"] = a.isUtility }
  let d = try! JSONSerialization.data(withJSONObject: out)
  print(String(data: d, encoding: .utf8)!)
}
