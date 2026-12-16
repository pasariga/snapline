namespace Snapline.Core;

/// <summary>
/// A reversible edit over the report's checked rows. PNGs stay shared and read-only;
/// edits replace immutable captions. Nothing touches the shelf or source files.
/// </summary>
internal sealed class ReportStoryboard
{
    private readonly int[] _slots;
    private readonly ReportImage[] _steps;
    internal int Index { get; private set; }
    internal int Count => _steps.Length;
    internal ReportImage Current => _steps[Index];

    internal ReportStoryboard(IEnumerable<ReportImage?> rows, Guid? start = null)
    {
        var selected = rows.Select((image, slot) => (image, slot)).Where(x => x.image != null).ToArray();
        _slots = selected.Select(x => x.slot).ToArray();
        _steps = selected.Select(x => x.image!).ToArray();
        if (Count is 0 or > CaptureReport.MaxImages || _steps.DistinctBy(x => x.Id).Count() != Count)
            throw new ArgumentException("Expected unique selected pictures.", nameof(rows));
        Index = start == null ? 0 : Array.FindIndex(_steps, x => x.Id == start);
        if (Index < 0) throw new ArgumentException("Expected a selected picture.", nameof(start));
    }

    internal void SetCaption(string text) => _steps[Index] = Current with { Caption = text };

    // Move the cursor, or move the picture and keep editing the same picture.
    internal bool Step(int delta, bool movePicture)
    {
        int next = Index + delta;
        if (delta is not (-1 or 1) || next < 0 || next >= Count) return false;
        if (movePicture) (_steps[Index], _steps[next]) = (_steps[next], _steps[Index]);
        Index = next;
        return true;
    }

    // On Apply only: the editor places these rows back into the original checked
    // slots. Unchecked captures (and their captions) are not part of the edit.
    internal IEnumerable<(int Slot, ReportImage Image)> Changes() => _slots.Zip(_steps);
}
