using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Snapline.UI;

/// <summary>One frozen drawing per design. The card supplies motion; the ornament never ticks.</summary>
internal static class HangingOrnament
{
    private static readonly Lazy<DrawingImage> Postcard = new(() => Draw(postcard: true));
    private static readonly Lazy<DrawingImage> Chime = new(() => Draw(postcard: false));

    internal static Image? Create(string? style)
    {
        var design = style switch { "postcard" => Postcard, "chime" => Chime, _ => null };
        return design == null ? null : new Image
        {
            Source = design.Value, Width = 42, Height = 32, IsHitTestVisible = false, Focusable = false,
        };
    }

    private static DrawingImage Draw(bool postcard)
    {
        var surface = new DrawingGroup();
        var ink = new SolidColorBrush(Color.FromRgb(0x58, 0x49, 0x39));
        var line = new Pen(ink, 0.85);
        var gold = new SolidColorBrush(Color.FromRgb(0xF5, 0xC5, 0x6B));
        var sea = new SolidColorBrush(Color.FromRgb(0x42, 0x98, 0x9C));
        using (var pen = surface.Open())
        {
            pen.DrawRectangle(Brushes.Transparent, null, new Rect(0, 0, 42, 32));
            if (postcard)
            {
                pen.DrawLine(line, new Point(17, 0), new Point(13, 9));
                pen.DrawLine(line, new Point(25, 0), new Point(29, 9));
                pen.PushTransform(new RotateTransform(-5, 21, 16));
                pen.DrawRoundedRectangle(Brushes.FloralWhite, line, new Rect(4, 8, 34, 20), 2, 2);
                pen.DrawRectangle(Brushes.LightCyan, null, new Rect(7, 11, 15, 14));
                pen.DrawEllipse(gold, null, new Point(17, 15), 2, 2);
                pen.DrawGeometry(sea, null, Geometry.Parse("M7,21 L12,16 L17,21 L20,18 L22,21 V25 H7 Z"));
                pen.DrawRectangle(Brushes.Coral, null, new Rect(30, 11, 5, 6));
                pen.DrawGeometry(null, line, Geometry.Parse("M25,21 H35 M25,24 H33"));
                pen.Pop();
            }
            else
            {
                pen.DrawGeometry(null, line, Geometry.Parse("M21,0 V7 M15,9 V18 M21,9 V27 M27,9 V18"));
                pen.DrawGeometry(gold, line, Geometry.Parse("M10,10 Q21,0 32,10 Z"));
                pen.DrawRoundedRectangle(sea, line, new Rect(13, 12, 4, 10), 1, 1);
                pen.DrawRoundedRectangle(gold, line, new Rect(19, 12, 4, 13), 1, 1);
                pen.DrawRoundedRectangle(sea, line, new Rect(25, 12, 4, 9), 1, 1);
                pen.DrawEllipse(Brushes.Coral, line, new Point(21, 29), 2, 2);
            }
        }
        var image = new DrawingImage(surface);
        image.Freeze();
        return image;
    }
}
