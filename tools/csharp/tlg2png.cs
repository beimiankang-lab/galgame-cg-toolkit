// 将 TLG5/6 图像批量转换为 PNG（复用 GARbroMod 的 GameRes/ArcFormats 实现）
// 编译：csc /out:tlg2png.exe /r:GameRes.dll /r:ArcFormats.dll /r:PresentationCore.dll /r:WindowsBase.dll tlg2png.cs
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Windows.Media.Imaging;
using GameRes;
using GameRes.Formats.KiriKiri;

class TlgConverter
{
    static string[] GAMES = {
        "Riddle Joker", "千恋万花", "星光咖啡馆与死神之蝶"
    };

    static int Main(string[] args)
    {
        bool apply = args.Length > 0 && args[0] == "--apply";
        var root = @"D:\Galgame\CG";
        FormatCatalog cat;
        try
        {
            cat = FormatCatalog.Instance;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine("FormatCatalog init FAILED: " + ex.ToString());
            return 1;
        }
        var imgList = cat.ImageFormats.ToList();
        var arcList = cat.ArcFormats.ToList();
        Console.WriteLine("ImageFormats={0} ArcFormats={1}", imgList.Count, arcList.Count);
        // MEF 在此独立 exe 中未组合 ArcFormats.dll；直接实例化公开的 TlgFormat。
        ImageFormat tlgFormat = imgList.FirstOrDefault(f => f.Tag == "TLG");
        if (tlgFormat == null) tlgFormat = new TlgFormat();
        ImageFormat pngFormat = ImageFormat.Png;
        if (pngFormat == null)
        {
            Console.Error.WriteLine("PNG format not registered!");
            return 1;
        }
        Console.WriteLine("TLG={0} PNG={1}", tlgFormat.Tag, pngFormat.Tag);

        int total = 0, ok = 0, bad = 0, skipped = 0;
        foreach (var game in GAMES)
        {
            var dir = Path.Combine(root, game);
            if (!Directory.Exists(dir)) { Console.WriteLine("MISSING DIR " + dir); continue; }
            var tlgs = Directory.GetFiles(dir, "*.tlg");
            Console.WriteLine("[{0}] {1} tlg files", game, tlgs.Length);
            foreach (var f in tlgs)
            {
                total++;
                string outPath = Path.ChangeExtension(f, ".png");
                if (File.Exists(outPath)) { skipped++; continue; }
                try
                {
                    using (var fs = File.OpenRead(f))
                    using (var bs = new BinaryStream(fs, Path.GetFileName(f)))
                    {
                        var meta = tlgFormat.ReadMetaData(bs);
                        if (meta == null) throw new Exception("ReadMetaData returned null");
                        var img = tlgFormat.Read(bs, meta);
                        if (img == null) throw new Exception("Read returned null");
                        using (var outfs = new FileStream(outPath, FileMode.Create, FileAccess.Write))
                            pngFormat.Write(outfs, img);
                        ok++;
                    }
                }
                catch (Exception ex)
                {
                    bad++;
                    Console.Error.WriteLine("BAD {0}: {1}", f, ex.Message);
                }
            }
        }
        Console.WriteLine("TOTAL={0} OK={1} BAD={2} SKIPPED={3} apply={4}", total, ok, bad, skipped, apply);
        return bad > 0 ? 2 : 0;
    }
}
