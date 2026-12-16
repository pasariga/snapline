import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Darwin

enum ReportImage {
    /// Keep expensive PNG decompression away from the UI thread, even for
    /// a 32-step import. The main actor receives only small display pixels.
    static func thumbnail(_ png: Data) throws -> Data {
        let output = NSMutableData()
        guard let source = CGImageSourceCreateWithData(png as CFData, nil),
              let small = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                  kCGImageSourceCreateThumbnailFromImageAlways: true,
                  kCGImageSourceThumbnailMaxPixelSize: 220
              ] as CFDictionary),
              let writer = CGImageDestinationCreateWithData(output as CFMutableData, UTType.png.identifier as CFString, 1, nil)
        else { throw ReportDraft.Failure.selection }
        CGImageDestinationAddImage(writer, small, nil)
        guard CGImageDestinationFinalize(writer) else { throw ReportDraft.Failure.selection }
        return output as Data
    }

    /// Consume one local, regular image through a single descriptor. Decode
    /// visible pixels only; never copy the source PNG chunks, EXIF or profile.
    static func freeze(_ url: URL) throws -> Data {
        guard url.isFileURL,
              (try? url.resourceValues(forKeys: [.volumeIsLocalKey]).volumeIsLocal) == true else {
            throw ReportDraft.Failure.selection
        }
        let fd = open(url.path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)
        guard fd >= 0 else { throw ReportDraft.Failure.selection }
        let input = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
        defer { try? input.close() }
        let maximum = 32 * 1024 * 1024
        var info = stat()
        guard fstat(fd, &info) == 0, (info.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG),
              info.st_size > 0, info.st_size <= maximum,
              let data = try input.read(upToCount: maximum + 1), data.count == info.st_size,
              let source = CGImageSourceCreateWithData(data as CFData, nil),
              let type = CGImageSourceGetType(source),
              [UTType.png, .jpeg, .heic, .tiff].map({ $0.identifier }).contains(type as String),
              CGImageSourceGetCount(source) == 1,
              CGImageSourceGetStatus(source) == .statusComplete,
              let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
              let width = props[kCGImagePropertyPixelWidth] as? Int,
              let height = props[kCGImagePropertyPixelHeight] as? Int,
              width > 0, height > 0, width <= 24_000_000 / height else {
            throw ReportDraft.Failure.selection
        }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: 2400
        ]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary),
              CGImageSourceGetStatusAtIndex(source, 0) == .statusComplete,
              let rgb = CGColorSpace(name: CGColorSpace.sRGB),
              let surface = CGContext(data: nil, width: image.width, height: image.height,
                  bitsPerComponent: 8, bytesPerRow: 0, space: rgb,
                  bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else {
            throw ReportDraft.Failure.selection
        }
        let rect = CGRect(x: 0, y: 0, width: image.width, height: image.height)
        surface.setFillColor(gray: 1, alpha: 1)
        surface.fill(rect)
        surface.draw(image, in: rect)
        let output = NSMutableData()
        guard let pixels = surface.makeImage(),
              let writer = CGImageDestinationCreateWithData(output as CFMutableData, UTType.png.identifier as CFString, 1, nil)
        else { throw ReportDraft.Failure.selection }
        CGImageDestinationAddImage(writer, pixels, nil)
        guard CGImageDestinationFinalize(writer) else { throw ReportDraft.Failure.selection }
        return output as Data
    }
}
