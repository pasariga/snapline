namespace Snapline.Core;

/// <summary>Composite straight, unassociated BGRA pixels onto the report's white paper.</summary>
internal static class ReportMatte
{
    internal static void OnWhite(Span<byte> pixels)
    {
        if (pixels.Length % 4 != 0) throw new ArgumentException("Expected complete BGRA pixels.");
        for (int i = 0; i < pixels.Length; i += 4)
        {
            int alpha = pixels[i + 3];
            if (alpha == 255) continue;
            int white = 255 * (255 - alpha) + 127;
            for (int channel = i; channel < i + 3; channel++)
                pixels[channel] = (byte)((pixels[channel] * alpha + white) / 255);
            pixels[i + 3] = 255;
        }
    }
}
