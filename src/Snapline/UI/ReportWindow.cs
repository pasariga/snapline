using System.IO;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Microsoft.Win32;
using Snapline.Core;

namespace Snapline.UI;

/// <summary>Opt-in snapshot of the shelf. Reordering or closing this draft never mutates the line.</summary>
internal sealed class ReportWindow : Window
{
    internal static string Command => Strings.CreateReport;
    private readonly TextBox _title = new() { MaxLength = 120, Padding = new Thickness(6) };
    private readonly StackPanel _rows = new();
    private readonly Button _save = new() { Padding = new Thickness(16, 6, 16, 6) };
    private readonly Button _review = new() { Content = Strings.Review,
        Padding = new Thickness(12, 6, 12, 6), Margin = new Thickness(0, 0, 10, 0) };
    private readonly TextBlock _status = new() { VerticalAlignment = VerticalAlignment.Center };
    private readonly List<Row> _items = [];
    private readonly Func<Guid, bool> _stillAvailable;
    private bool _busy;

    private sealed class Row(Pegged item)
    {
        internal readonly Pegged Item = item;
        internal readonly DockPanel Panel = new() { Margin = new Thickness(4, 5, 4, 5) };
        internal readonly CheckBox Select = new() { VerticalAlignment = VerticalAlignment.Center };
        internal readonly Image Preview = new() { Source = item.Thumb, Width = 126, Height = 82, Stretch = Stretch.Uniform };
        internal readonly Button Zoom = new() { Padding = new Thickness(0), IsEnabled = false,
            FlowDirection = FlowDirection.LeftToRight, ToolTip = Strings.ReviewFromStep };
        internal readonly TextBox Caption = new() { MaxLength = 180, Padding = new Thickness(6), IsEnabled = false,
            Margin = new Thickness(12, 0, 8, 0), VerticalAlignment = VerticalAlignment.Center };
        internal byte[]? Pixels;
    }

    internal ReportWindow(IEnumerable<Pegged> captures, Func<Guid, bool> stillAvailable)
    {
        _stillAvailable = stillAvailable;
        Title = Command;
        FlowDirection = Strings.Flow;
        WindowStartupLocation = WindowStartupLocation.CenterScreen;
        Width = Math.Min(760, SystemParameters.WorkArea.Width);
        Height = Math.Min(610, SystemParameters.WorkArea.Height);
        MinWidth = Math.Min(540, Width);
        MinHeight = Math.Min(360, Height);
        FontSize = 14;
        var root = new DockPanel { Margin = new Thickness(18) };
        Content = root;
        var top = new StackPanel();
        DockPanel.SetDock(top, Dock.Top);
        root.Children.Add(top);
        var titleLabel = new Label { Content = Strings.ReportTitle, Target = _title };
        top.Children.Add(titleLabel);
        top.Children.Add(_title);
        top.Children.Add(new TextBlock { TextWrapping = TextWrapping.Wrap, Margin = new Thickness(4, 12, 4, 10),
            Text = Strings.ReportInstructions });
        var bottom = new DockPanel { Margin = new Thickness(0, 12, 0, 0) };
        DockPanel.SetDock(bottom, Dock.Bottom);
        root.Children.Add(bottom);
        var cancel = new Button { Content = Strings.Cancel, IsCancel = true, Padding = _save.Padding,
            Margin = new Thickness(10, 0, 0, 0) };
        DockPanel.SetDock(cancel, Dock.Right);
        bottom.Children.Add(cancel);
        DockPanel.SetDock(_save, Dock.Right);
        _save.Click += async (_, _) => await SaveReport();
        bottom.Children.Add(_save);
        DockPanel.SetDock(_review, Dock.Right);
        _review.Click += (_, _) => Review();
        bottom.Children.Add(_review);
        bottom.Children.Add(_status);
        root.Children.Add(new ScrollViewer { Content = _rows, VerticalScrollBarVisibility = ScrollBarVisibility.Auto });
        _items.AddRange(captures.Select(item => new Row(item)));
        foreach (var row in _items)
        {
            row.Select.Checked += async (_, _) => await FreezeSelection(row);
            row.Select.Unchecked += (_, _) =>
            {
                row.Pixels = null;
                row.Preview.Source = row.Item.Thumb;
                RefreshRows();
            };
            var panel = row.Panel;
            row.Select.Width = 60;
            panel.Children.Add(row.Select);
            row.Zoom.Content = row.Preview;
            row.Zoom.Click += (_, _) => Review(row);
            panel.Children.Add(row.Zoom);
            var buttons = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
            DockPanel.SetDock(buttons, Dock.Right);
            panel.Children.Add(buttons);
            foreach (int delta in new[] { -1, 1 })
            {
                var move = new Button { Content = delta < 0 ? "↑" : "↓", Width = 36, Height = 30,
                    ToolTip = delta < 0 ? Strings.MoveUp : Strings.MoveDown };
                AutomationProperties.SetName(move, (string)move.ToolTip);
                move.Click += (_, _) =>
                {
                    int from = _items.IndexOf(row), to = from + delta;
                    if (to < 0 || to >= _items.Count) return;
                    _items.RemoveAt(from);
                    _items.Insert(to, row);
                    _rows.Children.Remove(panel);
                    _rows.Children.Insert(to, panel);
                    RefreshRows();
                    move.Focus();
                    panel.BringIntoView();
                };
                buttons.Children.Add(move);
            }
            panel.Children.Add(row.Caption);
            _rows.Children.Add(panel);
        }
        Closing += (_, args) => args.Cancel = _busy;
        RefreshRows();
    }

    private void RefreshRows()
    {
        int selected = 0;
        for (int i = 0; i < _items.Count; i++)
        {
            var row = _items[i];
            bool included = row.Pixels != null;
            row.Caption.IsEnabled = row.Zoom.IsEnabled = included;
            AutomationProperties.SetName(row.Zoom, $"{row.Zoom.ToolTip} {i + 1}");
            row.Caption.ToolTip = Strings.OptionalCaption;
            AutomationProperties.SetName(row.Caption, $"{row.Caption.ToolTip} {i + 1}");
            AutomationProperties.SetName(row.Select, $"{Strings.Picture} {i + 1}");
            row.Select.Content = included ? $"{++selected:D3}" : "";
        }
        _save.Content = Strings.SaveDocx;
        _review.IsEnabled = _save.IsEnabled = selected > 0;
        _status.Text = $"{selected} / {_items.Count}  ·  {Strings.Selected}";
    }

    private void Busy(bool value)
    {
        _busy = value;
        IsEnabled = !value;
        if (value) _status.Text = Strings.Preparing;
        else RefreshRows();
    }

    private void Review(Row? start = null)
    {
        var draft = new ReportStoryboard(_items.Select(row => row.Pixels == null ? null :
            new ReportImage(row.Item.Id, row.Pixels, row.Caption.Text)), start?.Item.Id);
        if (new StoryboardWindow(draft) { Owner = this }.ShowDialog() != true) return;
        var selected = _items.Where(row => row.Pixels != null).ToDictionary(row => row.Item.Id);
        foreach (var (slot, image) in draft.Changes())
        {
            var row = selected[image.Id];
            _items[slot] = row;
            if (row.Caption.Text != image.Caption) row.Caption.Text = image.Caption;
        }
        _rows.Children.Clear();
        foreach (var row in _items) _rows.Children.Add(row.Panel);
        RefreshRows();
        var current = selected[draft.Current.Id];
        current.Caption.Focus();
        current.Panel.BringIntoView();
    }

    private async Task FreezeSelection(Row row)
    {
        Busy(true);
        try
        {
            long remaining = CaptureReport.MaxBytes - _items.Sum(r => (long)(r.Pixels?.Length ?? 0));
            if (!_stillAvailable(row.Item.Id) || _items.Count(r => r.Pixels != null) >= CaptureReport.MaxImages)
                throw new InvalidDataException();
            var snapshot = await Task.Run(() => SnapshotPixels(row.Item.Path, remaining));
            row.Preview.Source = snapshot.Preview;
            row.Pixels = snapshot.Bytes;
        }
        catch (Exception)
        {
            row.Select.IsChecked = false;
            MessageBox.Show(this, Strings.CannotSelect, Title);
        }
        finally { Busy(false); row.Select.Focus(); }
    }

    internal static (byte[] Bytes, BitmapImage Preview) SnapshotPixels(string path, long remaining)
    {
        using var source = File.OpenRead(path);
        var decoder = BitmapDecoder.Create(source, BitmapCreateOptions.IgnoreColorProfile, BitmapCacheOption.None);
        if (decoder.Frames.Count != 1) throw new InvalidDataException();
        return FreezePixels(decoder.Frames[0], remaining);
    }

    internal static (byte[] Bytes, BitmapImage Preview) FreezePixels(BitmapSource frame, long remaining)
    {
        int width = frame.PixelWidth, height = frame.PixelHeight;
        if (width < 1 || height < 1 || (long)width * height > CaptureReport.MaxPixels)
            throw new InvalidDataException();
        // Decode indexed and premultiplied sources to straight BGRA before discarding transparency.
        // Copy only composited pixels into a clean surface: no original EXIF, palette or hidden RGB.
        var source = frame.Format == PixelFormats.Bgra32 ? frame :
            new FormatConvertedBitmap(frame, PixelFormats.Bgra32, null, 0);
        var bitmap = new WriteableBitmap(width, height, 96, 96, PixelFormats.Bgra32, null);
        int stride = checked(4 * width);
        int block = Math.Min(height, Math.Max(1, (1024 * 1024) / stride));
        var bufferPixels = new byte[checked(stride * block)];
        for (int y = 0; y < height; y += block)
        {
            int rows = Math.Min(block, height - y);
            var rect = new Int32Rect(0, y, width, rows);
            source.CopyPixels(rect, bufferPixels, stride, 0);
            ReportMatte.OnWhite(bufferPixels.AsSpan(0, stride * rows));
            bitmap.WritePixels(rect, bufferPixels, stride, 0);
        }
        var png = new PngBitmapEncoder();
        png.Frames.Add(BitmapFrame.Create(bitmap));
        using var buffer = new MemoryStream();
        png.Save(buffer);
        if (buffer.Length > remaining) throw new InvalidDataException();
        buffer.Position = 0;
        var preview = new BitmapImage();
        preview.BeginInit();
        preview.CacheOption = BitmapCacheOption.OnLoad;
        if (frame.PixelWidth >= frame.PixelHeight) preview.DecodePixelWidth = Math.Min(360, frame.PixelWidth);
        else preview.DecodePixelHeight = Math.Min(360, frame.PixelHeight);
        preview.StreamSource = buffer;
        preview.EndInit();
        preview.Freeze();
        return (buffer.ToArray(), preview);
    }

    private async Task SaveReport()
    {
        bool saved = false;
        try
        {
            var dialog = new SaveFileDialog { Filter = $"{Strings.DocxFilter} (*.docx)|*.docx", DefaultExt = ".docx",
                FileName = "Snapline-report.docx", OverwritePrompt = false };
            if (dialog.ShowDialog(this) != true) return;
            var title = _title.Text;
            var rtl = Strings.IsRtl;
            var images = _items.Where(r => r.Pixels != null)
                .Select(r => new ReportImage(r.Item.Id, r.Pixels!, r.Caption.Text)).ToArray();
            Busy(true);
            var path = dialog.FileName;
            var inbox = Inbox.Folder;
            await Task.Run(() =>
            {
                CaptureReport.CheckDestination(path, Settings.Folder, inbox);
                CaptureReport.SaveNew(path, title, images, rtl);
            });
            saved = true;
        }
        catch (Exception)
        {
            MessageBox.Show(this, Strings.ExportError, Title);
        }
        finally { Busy(false); }
        if (saved && IsVisible) DialogResult = true;
    }
}
