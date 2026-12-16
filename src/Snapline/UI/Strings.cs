using System.Globalization;

namespace Snapline.UI;

/// <summary>All application captions. Every entry must provide English, Arabic and Simplified Chinese.</summary>
public static partial class Strings
{
    public static event Action? LanguageChanged;

    public static string Language { get; private set; } = "en";
    public static bool IsRtl => Language == "ar";

    internal static void Refresh(string? chosen, CultureInfo system)
    {
        var resolved = chosen switch
        {
            "en" or "ar" or "zh-CN" => chosen,
            _ => system.TwoLetterISOLanguageName switch
            {
                "ar" => "ar",
                "zh" => "zh-CN",
                _ => "en",
            },
        };
        if (Language == resolved) return;
        Language = resolved;
        LanguageChanged?.Invoke();
    }

    private static string L(string en, string ar, string zh) =>
        Language switch { "ar" => ar, "zh-CN" => zh, _ => en };

    public const string AppName = "Snapline";
    public static string ClearAll => L("Clear all", "إزالة الكل", "清空全部");
    public static string AutoHideDelay => L("Auto-hide delay (seconds)", "مهلة الإخفاء التلقائي (بالثواني)", "离开后自动隐藏（秒）");
    public static string ClearConfirm => L(
        "Take all captures off the line? Original image files will not be deleted.",
        "هل تريد إزالة كل اللقطات من الحبل؟ لن تُحذف ملفات الصور الأصلية.",
        "移除当前晾衣绳上的全部截图？原始图片不会被删除。");
    public static string Tagline => L("Screenshots, hung out to dry.", "لقطات الشاشة، معلّقة على الحبل.", "随手一截，随手一挂。");

    public static string ShowLine => L("Show line", "إظهار الحبل", "显示晾衣绳");
    public static string HideLine => L("Hide line", "إخفاء الحبل", "隐藏晾衣绳");
    public static string TakeEverythingDown => L("Take everything down", "إنزال كل اللقطات", "全部取下");
    public static string NewCapture => L("New capture", "لقطة جديدة", "截图");
    public static string NewCaptureTip => L(
        "Click to take a new screenshot (Win+Shift+S)",
        "انقر لالتقاط لقطة شاشة جديدة (Win+Shift+S)",
        "点击截取屏幕（Win+Shift+S）");
    public static string CatchClipboard => L("Catch clipboard captures", "التقاط صور الحافظة", "接收剪贴板截图");
    public static string CatchClipboardTip => L(
        "Win+Shift+S and PrtScn captures hang even when no file is saved",
        "لقطات Win+Shift+S وPrtScn تُعلَّق حتى لو لم يُحفظ ملف",
        "使用 Win+Shift+S 或 PrtScn 截图时，即使不保存文件也能挂上晾衣绳");
    public static string StayDownWhileUnused => L("Stay down until each capture is used", "يبقى الحبل ظاهرًا حتى تُستخدم كل لقطة", "有未使用的截图时不隐藏");
    public static string StayDownWhileUnusedTip => L(
        "The line waits while a capture has not been copied, dragged or opened",
        "ينتظر الحبل ما دامت هناك لقطة لم تُنسخ أو تُسحب أو تُفتح",
        "只有所有截图都已复制、拖出或打开过，晾衣绳才会自动隐藏");
    public static string TakeDownAfterDrag => L("Take down after dragging into an app", "إنزال اللقطة بعد سحبها إلى تطبيق", "拖入应用后取下截图");
    public static string TakeDownAfterDragTip => L(
        "A photo dropped into a chat or an app leaves the line, like one saved to a folder",
        "الصورة التي تُفلت في محادثة أو تطبيق تغادر الحبل، كالتي تُحفظ في مجلد",
        "将截图拖进聊天窗口或其他应用后自动取下，和拖进文件夹时一样");
    public static string RevealAtTopEdge => L(
        "Bring the line down when the pointer rests at the top edge",
        "إنزال الحبل عندما يستقر المؤشر عند الحافة العلوية",
        "指针停在屏幕顶端时显示晾衣绳");
    public static string RevealAtTopEdgeTip => L(
        "Hold the pointer still against the top of the screen for half a second. Off, the shortcut and the tray icon show the line.",
        "ثبّت المؤشر عند أعلى الشاشة نصف ثانية. عند الإيقاف، يُظهر الحبلَ الاختصارُ وأيقونةُ شريط المهام.",
        "将指针停在屏幕顶端半秒。关闭后，仍可使用快捷键或托盘图标显示晾衣绳。");
    public static string OpenScreenshotsFolder => L("Open Screenshots folder", "فتح مجلد لقطات الشاشة", "打开屏幕截图文件夹");
    public static string OpenInboxFolder => L("Open caught captures folder", "فتح مجلد اللقطات الملتقطة", "打开收集的截图文件夹");
    public static string Sounds => L("Sounds", "الأصوات", "音效");
    public static string StartWithWindows => L("Start with Windows", "التشغيل مع Windows", "开机自动启动");
    public static string Settings => L("Settings…", "الإعدادات…", "设置…");
    public static string About => L("About Snapline", "حول Snapline", "关于 Snapline");
    public static string Quit => L("Quit Snapline", "إنهاء Snapline", "退出 Snapline");

    public static string Copy => L("Copy", "نسخ", "复制");
    public static string CopyText => L("Copy text", "نسخ النص", "复制文字");
    public static string Open => L("Open", "فتح", "打开");
    public static string Edit => L("Edit", "تحرير", "编辑");
    public static string MarkUp => L("Mark up", "تعليم", "标注");
    public static string EditInPaint => L("Edit in Paint", "تحرير في الرسام", "用画图编辑");
    public static string Pen => L("Pen", "قلم", "画笔");
    public static string Highlighter => L("Highlighter", "قلم تمييز", "荧光笔");
    public static string Circle => L("Circle", "دائرة", "圆形");
    public static string Box => L("Box", "مربع", "矩形");
    public static string Arrow => L("Arrow", "سهم", "箭头");
    public static string TextTool => L("Text", "نص", "文字");
    public static string Blur => L("Blur", "تمويه", "模糊");
    public static string NewNote => L("New note", "ملاحظة جديدة", "新建便签");
    public static string Menu => L("Menu", "القائمة", "菜单");
    public static string EditNote => L("Edit note", "تحرير الملاحظة", "编辑便签");
    public static string NoteColour => L("Note colour", "لون الملاحظة", "便签颜色");
    public static string NotePlaceholder => L("Write a note…", "اكتب ملاحظة…", "写点什么…");
    public static string Colour => L("Colour", "اللون", "颜色");
    public static string Thickness => L("Thickness", "السُّمك", "粗细");
    public static string Undo => L("Undo", "تراجع", "撤销");
    public static string Redo => L("Redo", "إعادة", "重做");
    public static string Revert => L("Revert to original", "العودة إلى الأصل", "恢复原图");
    public static string Done => L("Done", "تم", "完成");
    public static string Saved => L("Saved", "تم الحفظ", "已保存");
    public static string Reverted => L("Back to the original", "عادت إلى الأصل", "已恢复原图");
    public static string CouldNotSave => L("Could not save", "تعذّر الحفظ", "无法保存");
    public static string ShowInExplorer => L("Show in Explorer", "إظهار في مستكشف الملفات", "在文件资源管理器中显示");
    public static string KeepOnLine => L("Keep on the line", "إبقاؤها على الحبل", "固定在晾衣绳上");
    public static string SaveToDesktop => L("Save to Desktop", "حفظ على سطح المكتب", "保存到桌面");
    public static string SaveToScreenshots => L("Save to Pictures\\Screenshots", "حفظ في الصور\\لقطات الشاشة", "保存到“图片”中的“屏幕截图”文件夹");
    public static string Discard => L("Discard", "تجاهل", "丢弃");
    public static string TakeDown => L("Take down", "إنزال", "取下");
    public static string MoveToRecycleBin => L("Move to Recycle Bin", "نقل إلى سلة المحذوفات", "移到回收站");

    public static string Hint => L("Take a screenshot and it will hang here", "التقط لقطة شاشة وستُعلَّق هنا", "截张图，就会挂在这里");
    public static string Copied => L("Copied", "تم النسخ", "已复制");
    public static string TextCopied => L("Text copied", "تم نسخ النص", "文字已复制");
    public static string JustNow => L("just now", "الآن", "刚刚");
    public static string MinutesAgo => L("{0} min ago", "قبل {0} د", "{0} 分钟前");
    public static string HoursAgo => L("{0} h ago", "قبل {0} س", "{0} 小时前");

    public static string SettingsTitle => L("Settings", "الإعدادات", "设置");
    public static string SectionLine => L("The line", "الحبل", "晾衣绳");
    public static string SectionLook => L("Look", "المظهر", "外观");
    public static string SectionCaptures => L("Captures", "اللقطات", "截图");
    public static string SectionGeneral => L("General", "عام", "通用");
    public static string Shortcut => L("Show or hide the line", "إظهار الحبل أو إخفاؤه", "显示或隐藏晾衣绳");
    public static string ShortcutTip => L(
        "Click here and press the keys you want, like Ctrl+Alt+Shift+T",
        "انقر هنا واضغط المفاتيح التي تريدها، مثل Ctrl+Alt+Shift+T",
        "点击此处，按下希望使用的组合键，例如 Ctrl+Alt+Shift+T");
    public static string LineDistance => L("Distance from the top of the screen", "المسافة من أعلى الشاشة", "距屏幕顶端的距离");
    public static string LineDistanceTip => L(
        "You can also drag the line itself up or down",
        "يمكنك أيضًا سحب الحبل نفسه للأعلى أو للأسفل",
        "也可以直接上下拖动晾衣绳");
    public static string RopeColor => L("Line colour", "لون الحبل", "绳子颜色");
    public static string PegStyle => L("Clothespins", "المشابك", "夹子样式");
    public static string Bows => L("Bows at the ends of the line", "عُقد على طرفَي الحبل", "绳子两端显示蝴蝶结");
    public static string AutoArrange => L("Arrange photos evenly along the line", "ترتيب الصور بالتساوي على طول الحبل", "等距排列截图");
    public static string AutoArrangeTip => L("Off, each photo stays where you put it", "عند الإيقاف، تبقى كل صورة حيث وضعتها", "关闭后，截图会停在你放置的位置");
    public static string Appearance => L("Appearance", "السمة", "主题");
    public static string LanguageLabel => L("Language", "اللغة", "语言");
    public static string Auto => L("Follow Windows", "حسب Windows", "跟随 Windows");
    public static string Light => L("Light", "فاتح", "浅色");
    public static string Dark => L("Dark", "داكن", "深色");
    public static string CaughtCapturesFolder => L("Caught captures are saved to", "تُحفظ اللقطات الملتقطة في", "收集的截图保存在");
    public static string Change => L("Change…", "تغيير…", "更改…");
    public static string InboxFolderRefused => L(
        "Caught captures need a folder of their own, because discarding one sends it to the Recycle Bin. Pick a folder that is not your Desktop, Pictures, Screenshots or a watched folder, and not a parent of them.",
        "تحتاج اللقطات الملتقطة إلى مجلد خاص بها، لأن التخلص من لقطة يرسلها إلى سلة المحذوفات. اختر مجلدًا ليس سطح المكتب ولا الصور ولا لقطات الشاشة ولا مجلدًا مراقبًا، وليس مجلدًا يحتويها.",
        "请为收集的截图选择单独的文件夹，丢弃截图时会将其移到回收站。不能选择桌面、图片、屏幕截图、正在监听的文件夹或它们的上级文件夹。");
    public static string WatchFoldersLabel => L("Folders watched for new screenshots", "المجلدات المراقَبة للقطات الجديدة", "监听以下文件夹中的新截图");
    public static string AddFolder => L("Add folder…", "إضافة مجلد…", "添加文件夹…");
    public static string RemoveFolder => L("Remove", "إزالة", "移除");
    public static string SettingsFooter => L(
        "Changes apply right away. Everything lives in {0}.",
        "تُطبَّق التغييرات فورًا. كل شيء محفوظ في {0}.",
        "更改立即生效。设置保存在 {0}。");

    public static string WelcomeTitle => L("Snapline is on the line", "Snapline جاهز", "Snapline 已就绪");
    public static string WelcomeBody => L(
        "Take a screenshot and it hangs at the top of the screen. Rest the pointer against the top edge to bring the line down, or press {0}.",
        "التقط لقطة شاشة وستُعلَّق أعلى الشاشة. ثبّت المؤشر عند الحافة العلوية لإنزال الحبل، أو اضغط {0}.",
        "新截图会挂在屏幕顶部。把指针停在屏幕顶端，或按 {0}，即可显示晾衣绳。");
    public static string AboutBody => L(
        "Click a photo to copy it. Press and hold to edit it. Double click to open it.\nDrag it along the line to reorder, into an app to send a copy, into a folder to keep it, or to the Recycle Bin to let it go.\nRest the pointer against the top edge of the screen, or press {0}, to bring the line down.",
        "انقر على صورة لنسخها. اضغط مطوّلًا لتحريرها. انقر نقرًا مزدوجًا لفتحها.\nاسحبها على طول الحبل لإعادة الترتيب، أو إلى تطبيق لإرسال نسخة، أو إلى مجلد للاحتفاظ بها، أو إلى سلة المحذوفات للتخلص منها.\nثبّت المؤشر عند الحافة العلوية للشاشة، أو اضغط {0}، لإنزال الحبل.",
        "单击截图即可复制，长按可编辑，双击可打开。\n沿绳子拖动可调整顺序，拖到应用中可发送副本，拖到文件夹可保存，拖到回收站可丢弃。\n将指针停在屏幕顶端，或按 {0}，即可显示晾衣绳。");

    public static string NoteName(string key) => key switch
    {
        "yellow" => L("Yellow", "أصفر", "黄色"),
        "pink" => L("Pink", "وردي", "粉色"),
        "blue" => L("Blue", "أزرق", "蓝色"),
        "green" => L("Green", "أخضر", "绿色"),
        "orange" => L("Orange", "برتقالي", "橙色"),
        _ => key,
    };

    public static string ColorName(string key) => key switch
    {
        "bronze" => L("Bronze", "برونزي", "古铜色"),
        "gray" => L("Gray", "رمادي", "灰色"),
        "black" => L("Black", "أسود", "黑色"),
        "white" => L("White", "أبيض", "白色"),
        "red" => L("Red", "أحمر", "红色"),
        "blue" => L("Blue", "أزرق", "蓝色"),
        "green" => L("Green", "أخضر", "绿色"),
        "gold" => L("Gold", "ذهبي", "金色"),
        "pink" => L("Pink", "وردي", "粉色"),
        "purple" => L("Purple", "بنفسجي", "紫色"),
        _ => key,
    };

    public static string PegName(string key) => key switch
    {
        "wood" => L("Wooden", "خشبي", "木质"),
        "metal" => L("Aluminium", "ألومنيوم", "铝制"),
        "mixed" => L("Coloured plastic, mixed", "بلاستيك ملوّن متنوّع", "彩色塑料（混搭）"),
        "red" => L("Red plastic", "بلاستيك أحمر", "红色塑料"),
        "blue" => L("Blue plastic", "بلاستيك أزرق", "蓝色塑料"),
        "green" => L("Green plastic", "بلاستيك أخضر", "绿色塑料"),
        "yellow" => L("Yellow plastic", "بلاستيك أصفر", "黄色塑料"),
        _ => key,
    };

    public static string StartupFailure => L("Snapline could not start.", "تعذر تشغيل Snapline.", "无法启动 Snapline。");
    public static string AboutStorage => L(
        "Caught captures live in\n{0}\n\nSettings: {1}",
        "مجلد اللقطات الملتقطة\n{0}\n\nالإعدادات: {1}",
        "收集的截图保存在\n{0}\n\n设置文件：{1}");
    public static string CompactFlight => L(
        "Compact preview for large captures (45% screen width)",
        "معاينة مصغرة للقطات الكبيرة (45٪ من عرض الشاشة)",
        "缩小大幅截图的飞入预览（屏宽的 45%）");
    public static string CompactFlightTip => L(
        "Only the transient animation preview changes; original captures stay full resolution.",
        "يتغير عرض الحركة فقط؛ تبقى اللقطات الأصلية بالدقة الكاملة.",
        "仅缩小动画预览，原始截图保留完整分辨率。");
    public static string Decoration => L("Hanging ornament", "زينة معلقة", "截图挂饰");
    public static string NoDecoration => L("None", "بلا زينة", "无");
    public static string Postcard => L("Postcard", "بطاقة بريدية", "明信片");
    public static string WindChime => L("Wind chime", "جرس الريح", "风铃");
    public static string DocxFilter => L("Word document", "مستند Word", "Word 文档");

    public static string CreateReport => L("Create picture report…", "إنشاء تقرير بالصور…", "创建截图报告…");
    public static string Review => L("Review…", "مراجعة…", "审阅…");
    public static string ReviewFromStep => L("Review sequence from this step", "مراجعة التسلسل من هذه الخطوة", "从这一步开始审阅");
    public static string ReportTitle => L("Report title (optional)", "عنوان التقرير (اختياري)", "报告标题（可选）");
    public static string ReportInstructions => L(
        "Select pictures and review the previews. Add captions and arrange top to bottom. Only checked pictures are frozen and included. Transparency becomes white. Check visible details before saving to a new local file.",
        "حدد الصور وراجع المعاينات. أضف تعليقات ورتّب من الأعلى للأسفل. تُحفظ نسخة ثابتة من الصور المحددة فقط. تُستبدل الشفافية بالأبيض. تحقق من التفاصيل المرئية قبل الحفظ في ملف محلي جديد.",
        "勾选要导出的截图，检查预览，按从上到下的顺序排列并添加图注。只导出勾选时的图像，透明区域将显示为白色。请检查画面中的敏感信息，再另存为本地新文件。");
    public static string Cancel => L("Cancel", "إلغاء", "取消");
    public static string MoveUp => L("Move up", "تحريك لأعلى", "上移");
    public static string MoveDown => L("Move down", "تحريك لأسفل", "下移");
    public static string OptionalCaption => L("Optional caption", "تعليق اختياري", "图注（可选）");
    public static string Picture => L("Picture", "صورة", "截图");
    public static string SaveDocx => L("Save DOCX", "حفظ DOCX", "保存 DOCX");
    public static string Selected => L("Selected", "المحدد", "已选");
    public static string Preparing => L("Preparing…", "جارٍ التحضير…", "正在准备…");
    public static string CannotSelect => L(
        "Cannot add this picture. Check the file or reduce the selection (32 still images, 24 MP each, 96 MiB total PNG).",
        "تعذر إضافة الصورة. تحقق من الملف أو قلل التحديد (32 صورة ثابتة، 24 ميغابكسل لكل صورة، 96 ميبيبايت PNG إجمالاً).",
        "无法添加这张图。请检查文件或减少选择。最多可选 32 张静态图片，每张不超过 2400 万像素，PNG 总计不超过 96 MiB。");
    public static string ExportError => L(
        "Nothing was exported. Choose a new .docx in a local folder outside Snapline storage (no linked folders). Existing files will not be replaced.",
        "لم يتم التصدير. اختر ملف .docx جديدًا في مجلد محلي غير مرتبط خارج مساحة تخزين Snapline. لن يتم استبدال الملفات الموجودة.",
        "未能导出。请选择 Snapline 存储目录以外的本地文件夹（不含链接），并使用新的 .docx 文件名。已有文件不会被覆盖。");

    public static string StoryboardTitle => L("Review picture sequence", "مراجعة تسلسل الصور", "审阅截图顺序");
    public static string Previous => L("Previous", "السابق", "上一张");
    public static string Next => L("Next", "التالي", "下一张");
    public static string MoveEarlier => L("Move earlier", "تقديم", "前移");
    public static string MoveLater => L("Move later", "تأخير", "后移");
    public static string ActualSize => L("Actual size", "الحجم الفعلي", "原始大小");
    public static string StepCaption => L("Step caption (optional)", "تعليق على الخطوة (اختياري)", "步骤图注（可选）");
    public static string ApplyDraft => L("Apply to draft", "تطبيق على المسودة", "应用到草稿");
    public static string DiscardEdits => L("Discard edits", "إلغاء التعديلات", "放弃更改");
    public static string ReviewShortcuts => L(
        "Ctrl+PgUp/PgDn to review · Ctrl+↑/↓ to reorder",
        "للمراجعة Ctrl+PgUp/PgDn · لإعادة الترتيب Ctrl+↑/↓",
        "Ctrl+PgUp/PgDn 切换图片 · Ctrl+↑/↓ 调整顺序");
    public static string Fit => L("Fit", "ملاءمة", "适应窗口");
    public static string Step => L("Step", "الخطوة", "步骤");
    public static string Caption => L("Caption", "التعليق", "图注");
    public static string LoadingPreview => L("Loading preview…", "جارٍ تحميل المعاينة…", "正在加载预览…");
    public static string PreviewUnavailable => L(
        "Preview unavailable. Try Fit or return to the draft.",
        "المعاينة غير متاحة. جرب الملاءمة أو عُد إلى المسودة.",
        "无法预览。请尝试“适应窗口”或返回草稿。");
}
