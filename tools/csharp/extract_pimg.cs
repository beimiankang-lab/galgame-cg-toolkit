// 从 xp3 中提取 PSB/E-mote .pimg 嵌套归档的纹理为 PNG。
// 编译：csc /out:extract_pimg.exe /r:GameRes.dll /r:ArcFormats.dll /r:PresentationCore.dll /r:WindowsBase.dll extract_pimg.cs
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using GameRes;
using GameRes.Formats;
using GameRes.Formats.KiriKiri;
using GameRes.Formats.Emote;

class PimgExtract
{
    static int Main(string[] args)
    {
        try { return MainImpl(args); }
        catch (Exception ex)
        {
            string msg;
            try { msg = ex.GetType().FullName + " :: " + ex.Message; }
            catch { msg = "<exception details unavailable>"; }
            Console.Error.WriteLine("FATAL: " + msg);
            try { File.WriteAllText(@"C:\Users\46311\AppData\Local\Temp\pimg_err.txt", msg); } catch { }
            return 99;
        }
    }

    static int MainImpl(string[] args)
    {
        if (args.Length < 3)
        {
            Console.WriteLine("Usage: extract_pimg.exe <xp3> <title> <outdir>");
            return 1;
        }
        string path = args[0], title = args[1], outdir = args[2];
        Directory.CreateDirectory(outdir);
        string formatsDat = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat");
        using (Stream s = File.OpenRead(formatsDat))
            FormatCatalog.Instance.DeserializeScheme(s);

        var catalog = FormatCatalog.Instance;
        var opener = catalog.ArcFormats.FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        var scheme = opener.Scheme as Xp3Scheme;
        ICrypt crypt = null;
        if (scheme != null) scheme.KnownSchemes.TryGetValue(title, out crypt);
        Console.WriteLine("crypt=" + (crypt == null ? "null" : crypt.GetType().FullName));

        var mapField = typeof(FormatCatalog).GetField("m_game_map", BindingFlags.Instance | BindingFlags.NonPublic);
        var gameMap = (Dictionary<string, string>)mapField.GetValue(catalog);
        gameMap[Path.GetFileName(path)] = title;
        catalog.ParametersRequest += delegate(object sender, ParametersRequestEventArgs e)
        {
            e.InputResult = true;
            e.Options = new Xp3Options { Scheme = crypt };
        };

        var png = ImageFormat.Png;
        var psbOpener = catalog.ArcFormats.FirstOrDefault(a => a is PsbOpener) as PsbOpener;
        if (psbOpener == null) { Console.WriteLine("no PsbOpener!"); return 2; }

        string tmpdir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "pimg_tmp_" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(tmpdir);
        int ok = 0, bad = 0, textures = 0, skipped = 0;
        using (var view = new ArcView(path))
        {
            ArcFile arc = opener.TryOpen(view);
            if (arc == null) { Console.WriteLine("xp3 TryOpen null"); return 3; }
            var pimgs = arc.Dir.Where(e => e.Type == "archive" || e.Name.EndsWith(".pimg", StringComparison.OrdinalIgnoreCase)).ToList();
            Console.WriteLine("pimgs=" + pimgs.Count);
            foreach (var entry in pimgs)
            {
                string name = Path.GetFileNameWithoutExtension(entry.Name.Replace('\\', '/'));
                string tmp = Path.Combine(tmpdir, name + ".pimg");
                try
                {
                    using (var st = arc.OpenEntry(entry))
                    using (var fs = File.Create(tmp))
                        st.CopyTo(fs);
                    using (var pv = new ArcView(tmp))
                    {
                        ArcFile parc = psbOpener.TryOpen(pv);
                        if (parc == null) { Console.WriteLine("  PSB open FAIL: " + entry.Name); bad++; continue; }
                        int ti = 0;
                        foreach (var te in parc.Dir)
                        {
                            string outp = Path.Combine(outdir, name + (parc.Dir.Count > 1 ? "_" + ti : "") + ".png");
                            if (File.Exists(outp)) { skipped++; ti++; continue; }
                            try
                            {
                                using (var dec = parc.OpenImage(te))
                                {
                                    var img = dec.Image;
                                    using (var ofs = File.Create(outp))
                                        png.Write(ofs, img);
                                    textures++;
                                }
                            }
                            catch (Exception ex)
                            {
                                Console.WriteLine("  tex FAIL " + te.Name + ": " + ex.GetType().Name + ": " + ex.Message);
                                if (File.Exists(outp)) try { File.Delete(outp); } catch { }
                            }
                            ti++;
                        }
                        ok++;
                    }
                }
                catch (Exception ex)
                {
                    Console.WriteLine("FAIL " + entry.Name + ": " + ex.GetType().Name + ": " + ex.Message);
                    bad++;
                }
            }
        }
        try { Directory.Delete(tmpdir, true); } catch { }
        Console.WriteLine("DONE ok=" + ok + " bad=" + bad + " textures=" + textures + " skipped=" + skipped);
        return bad > 0 ? 4 : 0;
    }
}
