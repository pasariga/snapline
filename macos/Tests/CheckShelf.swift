// Verify visible colored regions, not a fragile pixel-perfect snapshot:
// panel tilt varies per capture and display scale varies per runner.
import Foundation
import CoreGraphics
import ImageIO

let imageURL = URL(fileURLWithPath: CommandLine.arguments[1])
guard let source = CGImageSourceCreateWithURL(imageURL as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(source, 0, nil),
      image.width >= 1400, image.width <= 5600, image.width == 5 * image.height,
      let space = CGColorSpace(name: CGColorSpace.sRGB),
      let surface = CGContext(data: nil, width: image.width, height: image.height,
                              bitsPerComponent: 8, bytesPerRow: image.width * 4, space: space,
                              bitmapInfo: CGBitmapInfo.byteOrder32Big.rawValue | CGImageAlphaInfo.premultipliedLast.rawValue),
      let bytes = surface.data?.assumingMemoryBound(to: UInt8.self) else {
    fatalError("Expected a decodable 1400 × 280 point shelf bitmap")
}
surface.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
var colors = [0, 0, 0]
for pixel in 0..<(image.width * image.height) {
    let i = 4 * pixel
    if bytes[i] > 175 && bytes[i+1] < 100 && bytes[i+2] < 100 { colors[0] += 1 }
    if bytes[i+1] > 175 && bytes[i] < 100 && bytes[i+2] < 100 { colors[1] += 1 }
    if bytes[i+2] > 175 && bytes[i] < 100 && bytes[i+1] < 100 { colors[2] += 1 }
}
guard colors.allSatisfy({ $0 > 1000 }) else {
    fatalError("The shelf did not render all three generated cards: \(colors)")
}
print("Preview app rendered three synthetic cards: \(image.width) × \(image.height), marker pixels \(colors)")
