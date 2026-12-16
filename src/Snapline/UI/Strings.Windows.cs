using System.Globalization;
using System.Windows;

namespace Snapline.UI;

public static partial class Strings
{
    public static FlowDirection Flow => IsRtl ? FlowDirection.RightToLeft : FlowDirection.LeftToRight;

    public static void Refresh() => Refresh(Core.Settings.Current.Language, CultureInfo.CurrentUICulture);
}
