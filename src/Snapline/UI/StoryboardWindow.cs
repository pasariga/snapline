using System.Buffers.Binary;
using System.IO;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Snapline.Core;

namespace Snapline.UI;

/// <summary>Review only the frozen pictures in output order, not a print-layout simulation.</summary>
internal sealed class StoryboardWindow : Window
{
    private static string T(string en, string ar) => Strings.IsRtl ? ar : en;
    private readonly ReportStoryboard _draft;
    private readonly TextBlock _position = new() { FontSize = 17, FontWeight = FontWeights.SemiBold,
        VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(4, 0, 14, 0) };
    private readonly TextBox _caption = new() { MaxLength = 180, Padding = new Thickness(8, 6, 8, 6) };
    private readonly Image _picture = new() { Stretch = Stretch.Uniform, SnapsToDevicePixels = true };
    private readonly ScrollViewer _view = new() { FlowDirection = FlowDirection.LeftToRight };
    private readonly TextBlock _notice = new() { HorizontalAlignment = HorizontalAlignment.Center,
        VerticalAlignment = VerticalAlignment.Center, TextWrapping = TextWrapping.Wrap };
    private readonly Button _previous, _next, _earlier, _later, _detail;
    private bool _fullSize, _decoding, _pending, _closed;

    private static Button ActionButton(string label, string? key, Action click)
    {
        var button = new Button { Content = label, Padding = new Thickness(12, 6, 12, 6),
            Margin = new Thickness(3) };
        if (key != null)
        {
            button.ToolTip = key;
            AutomationProperties.SetAcceleratorKey(button, key);
        }
        button.Click += (_, _) => click();
        return button;
    }

    internal StoryboardWindow(ReportStoryboard draft)
    {
        _draft = draft;
        Title = T("Review picture sequence", "مراجعة تسلسل الصور");
        FontSize = 14;
        FlowDirection = Strings.Flow;
        WindowStartupLocation = WindowStartupLocation.CenterOwner;
        Width = Math.Min(1080, SystemParameters.WorkArea.Width);
        Height = Math.Min(790, SystemParameters.WorkArea.Height);
        MinWidth = Math.Min(580, Width);
        MinHeight = Math.Min(450, Height);
        UseLayoutRounding = true;

        var root = new DockPanel { Margin = new Thickness(14) };
        Content = root;
        var top = new WrapPanel { Margin = new Thickness(0, 0, 0, 10) };
        DockPanel.SetDock(top, Dock.Top);
        root.Children.Add(top);
        top.Children.Add(_position);
        top.Children.Add(_previous = ActionButton(T("Previous", "السابق"), "Ctrl+PgUp", () => Step(-1)));
        top.Children.Add(_next = ActionButton(T("Next", "التالي"), "Ctrl+PgDn", () => Step(1)));
        top.Children.Add(_earlier = ActionButton(T("Move earlier", "تقديم"), "Ctrl+↑", () => Step(-1, true)));
        top.Children.Add(_later = ActionButton(T("Move later", "تأخير"), "Ctrl+↓", () => Step(1, true)));
        top.Children.Add(_detail = ActionButton(T("Actual size", "الحجم الفعلي"), null, ToggleSize));

        var bottom = new StackPanel();
        DockPanel.SetDock(bottom, Dock.Bottom);
        root.Children.Add(bottom);
        var label = new Label { Content = T("Step caption (optional)", "تعليق على الخطوة (اختياري)"),
            Target = _caption, Margin = new Thickness(0, 6, 0, 0) };
        bottom.Children.Add(label);
        bottom.Children.Add(_caption);
        var actions = new DockPanel { Margin = new Thickness(0, 8, 0, 0) };
        bottom.Children.Add(actions);
        var apply = ActionButton(T("Apply to draft", "تطبيق على المسودة"), "Ctrl+Enter", Apply);
        var cancel = ActionButton(T("Discard edits", "إلغاء التعديلات"), "Esc", () => DialogResult = false);
        DockPanel.SetDock(apply, Dock.Right);
        DockPanel.SetDock(cancel, Dock.Right);
        actions.Children.Add(apply);
        actions.Children.Add(cancel);
        actions.Children.Add(new TextBlock { Margin = new Thickness(4), TextWrapping = TextWrapping.Wrap,
            VerticalAlignment = VerticalAlignment.Center, Text = T("Ctrl+PgUp/PgDn to review · Ctrl+↑/↓ to reorder",
                "للمراجعة Ctrl+PgUp/PgDn · لإعادة الترتيب Ctrl+↑/↓") });

        _view.Content = _picture;
        var stage = new Grid();
        stage.Children.Add(_view);
        stage.Children.Add(_notice);
        root.Children.Add(new Border { Child = stage, Background = SystemColors.ControlBrush,
            BorderBrush = SystemColors.ControlDarkBrush, BorderThickness = new Thickness(1),
            CornerRadius = new CornerRadius(6), Padding = new Thickness(6) });

        PreviewKeyDown += OnShortcut;
        Loaded += (_, _) => RefreshStep();
        Closed += (_, _) => { _closed = true; _picture.Source = null; };
        DpiChanged += (_, _) => SizePicture();
    }

    private void OnShortcut(object sender, KeyEventArgs args)
    {
        if (Keyboard.Modifiers == ModifierKeys.None && args.Key == Key.Escape)
        {
            args.Handled = true;
            DialogResult = false;
            return;
        }
        if (Keyboard.Modifiers != ModifierKeys.Control) return;
        switch (args.Key)
        {
            case Key.PageUp: Step(-1); break;
            case Key.PageDown: Step(1); break;
            case Key.Up: Step(-1, true); break;
            case Key.Down: Step(1, true); break;
            case Key.Enter: Apply(); break;
            default: return;
        }
        args.Handled = true;
    }

    private void ToggleSize()
    {
        _fullSize = !_fullSize;
        _detail.Content = _fullSize ? T("Fit", "ملاءمة") : T("Actual size", "الحجم الفعلي");
        RequestPreview();
    }

    private void Apply()
    {
        _draft.SetCaption(_caption.Text);
        DialogResult = true;
    }

    private void Step(int delta, bool move = false)
    {
        _draft.SetCaption(_caption.Text);
        if (!_draft.Step(delta, move)) return;
        RefreshStep(move);
    }

    private void RefreshStep(bool samePicture = false)
    {
        _position.Text = $"{T("Step", "الخطوة")} {_draft.Index + 1} / {_draft.Count}";
        _previous.IsEnabled = _earlier.IsEnabled = _draft.Index > 0;
        _next.IsEnabled = _later.IsEnabled = _draft.Index + 1 < _draft.Count;
        AutomationProperties.SetName(_caption, $"{_position.Text} · {T("Caption", "التعليق")}");
        AutomationProperties.SetName(_picture, _position.Text);
        if (!samePicture)
        {
            // Ctrl+Z must never put another step's caption into this one.
            _caption.IsUndoEnabled = false;
            _caption.Text = _draft.Current.Caption;
            _caption.IsUndoEnabled = true;
            _caption.CaretIndex = _caption.Text.Length;
            RequestPreview();
        }
        _caption.Focus();
    }

    // One decode in flight, only the most recent request queued. Never show a
    // stale screenshot beside a new caption, even while paging quickly.
    private async void RequestPreview()
    {
        _pending = true;
        _picture.Source = null;
        _notice.Text = T("Loading preview…", "جارٍ تحميل المعاينة…");
        if (_decoding) return;
        _decoding = true;
        try
        {
            while (_pending && !_closed)
            {
                _pending = false;
                var png = _draft.Current.Png;
                bool full = _fullSize;
                try
                {
                    var bitmap = await Task.Run(() => Decode(png, full));
                    if (_pending || _closed) continue;
                    _picture.Source = bitmap;
                    _notice.Text = "";
                    SizePicture();
                    _view.ScrollToHome();
                }
                catch (Exception)
                {
                    if (!_pending && !_closed)
                        _notice.Text = T("Preview unavailable. Try Fit or return to the draft.",
                            "المعاينة غير متاحة. جرب الملاءمة أو عُد إلى المسودة.");
                }
            }
        }
        finally { _decoding = false; }
    }

    private static BitmapImage Decode(byte[] png, bool full)
    {
        using var input = new MemoryStream(png, writable: false);
        var bitmap = new BitmapImage();
        bitmap.BeginInit();
        bitmap.CacheOption = BitmapCacheOption.OnLoad;
        if (!full)
        {
            // ReportWindow encoded these bytes as PNG. Bound only the review
            // surface; the document keeps the full, frozen pixels.
            int w = BinaryPrimitives.ReadInt32BigEndian(png.AsSpan(16));
            int h = BinaryPrimitives.ReadInt32BigEndian(png.AsSpan(20));
            if (w >= h && w > 1600) bitmap.DecodePixelWidth = 1600;
            if (h > w && h > 1600) bitmap.DecodePixelHeight = 1600;
        }
        bitmap.StreamSource = input;
        bitmap.EndInit();
        bitmap.Freeze();
        return bitmap;
    }

    private void SizePicture()
    {
        if (_picture.Source is not BitmapSource bitmap) return;
        _view.HorizontalScrollBarVisibility = _view.VerticalScrollBarVisibility =
            _fullSize ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled;
        var dpi = VisualTreeHelper.GetDpi(this);
        _picture.Width = _fullSize ? bitmap.PixelWidth / dpi.DpiScaleX : double.NaN;
        _picture.Height = _fullSize ? bitmap.PixelHeight / dpi.DpiScaleY : double.NaN;
    }
}
