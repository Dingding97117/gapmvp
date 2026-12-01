import Foundation
import PDFKit
import Vision
import CoreGraphics

// Local macOS Vision OCR helper.
// Usage: ocr_pdf <pdf-path> [max-pages]
// Output:
//   === META pages <page-count> ===
//   === PAGE <n> ===
//   <recognized text lines...>
// No network access; PDFs stay on this machine.

guard CommandLine.arguments.count > 1 else {
    FileHandle.standardError.write("usage: ocr_pdf <pdf> [max_pages]\n".data(using: .utf8)!)
    exit(2)
}
let url = URL(fileURLWithPath: CommandLine.arguments[1])
guard let doc = PDFDocument(url: url) else {
    FileHandle.standardError.write("cannot open pdf\n".data(using: .utf8)!)
    exit(3)
}
let maxPages = CommandLine.arguments.count > 2 ? (Int(CommandLine.arguments[2]) ?? doc.pageCount) : doc.pageCount
let limit = max(1, min(doc.pageCount, maxPages))
print("=== META pages \(doc.pageCount) ===")
let scale: CGFloat = 2.0
for i in 0..<limit {
    guard let page = doc.page(at: i) else { continue }
    let bounds = page.bounds(for: .mediaBox)
    let width = Int(bounds.width * scale)
    let height = Int(bounds.height * scale)
    guard width > 0, height > 0 else { continue }
    let colorSpace = CGColorSpaceCreateDeviceRGB()
    guard let ctx = CGContext(data: nil, width: width, height: height,
                              bitsPerComponent: 8, bytesPerRow: 0,
                              space: colorSpace,
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { continue }
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: width, height: height))
    ctx.scaleBy(x: scale, y: scale)
    page.draw(with: .mediaBox, to: ctx)
    guard let cg = ctx.makeImage() else { continue }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["zh-Hans", "en-US"]
    request.usesLanguageCorrection = true
    let handler = VNImageRequestHandler(cgImage: cg, options: [:])
    do {
        try handler.perform([request])
    } catch {
        FileHandle.standardError.write("vision error: \(error)\n".data(using: .utf8)!)
        continue
    }
    let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
    if lines.isEmpty { continue }
    print("=== PAGE \(i + 1) ===")
    print(lines.joined(separator: "\n"))
}
