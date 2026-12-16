using DocumentFormat.OpenXml.Packaging;
using DocumentFormat.OpenXml.Validation;
foreach(var path in args){
    using var doc = WordprocessingDocument.Open(path, false);
    var errors = new OpenXmlValidator().Validate(doc).ToList();
    Console.WriteLine($"{Path.GetFileName(path)}: {errors.Count} schema errors");
    foreach(var e in errors) Console.WriteLine($"{e.Description} {e.Path?.XPath}");
    if(errors.Count>0) Environment.ExitCode = 1;
}
