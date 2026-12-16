// batch_xp3.cs — batch-extract decrypted image entries from Yuzu-Soft xp3 archives.
// Usage: batch_xp3.exe <xp3 path> <game title key> <output dir>
// Compile with .NET Framework 4.x csc (C# 5), referencing GARbroMod DLLs.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using GameRes;
using GameRes.Formats;
using GameRes.Formats.KiriKiri;

class Batch
{
    static int Main(string[] args)
    {
        if (args.Length < 3)
        {
            Console.WriteLine("Usage: batch_xp3.exe <xp3> <title> <outdir>");
            return 1;
        }
        string path = args[0], title = args[1], outdir = args[2];
        Directory.CreateDirectory(outdir);

        string formatsDat = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat");
        using (Stream s = File.OpenRead(formatsDat))
            FormatCatalog.Instance.DeserializeScheme(s);

        var catalog = FormatCatalog.Instance;
        var opener = catalog.ArcFormats.FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        var scheme = opener == null ? null : opener.Scheme as Xp3Scheme;
        if (scheme == null) { Console.WriteLine("[FAIL] no Xp3Scheme"); return 2; }
        ICrypt crypt;
        if (!scheme.KnownSchemes.TryGetValue(title, out crypt))
        {
            Console.WriteLine("[FAIL] scheme not found: " + title); return 2;
        }
        Console.WriteLine("[ok] crypt = " + crypt.GetType().FullName);

        var mapField = typeof(FormatCatalog).GetField("m_game_map", BindingFlags.Instance | BindingFlags.NonPublic);
        var gameMap = (Dictionary<string, string>)mapField.GetValue(catalog);
        gameMap[Path.GetFileName(path)] = title;
        catalog.ParametersRequest += delegate(object sender, ParametersRequestEventArgs e)
        {
            e.InputResult = true;
            e.Options = new Xp3Options { Scheme = crypt };
        };

        using (var view = new ArcView(path))
        {
            ArcFile arc = opener.TryOpen(view);
            if (arc == null) { Console.WriteLine("[FAIL] TryOpen null"); return 3; }
            Console.WriteLine("[ok] entries = " + arc.Dir.Count);
            var images = arc.Dir.Where(e => e.Type == "image").ToList();
            Console.WriteLine("[ok] image entries = " + images.Count);
            int ok = 0, bad = 0;
            foreach (var entry in images)
            {
                string name = Path.GetFileName(entry.Name.Replace('\\', '/'));
                if (string.IsNullOrEmpty(name)) name = "img_" + ok;
                string outpath = Path.Combine(outdir, name);
                // handle duplicate names by appending index
                int dup = 1;
                while (File.Exists(outpath))
                {
                    outpath = Path.Combine(outdir, Path.GetFileNameWithoutExtension(name) + "_" + dup + Path.GetExtension(name));
                    dup++;
                }
                try
                {
                    using (var st = arc.OpenEntry(entry))
                    using (var fs = File.Create(outpath))
                    {
                        st.CopyTo(fs);
                    }
                    // verify PNG magic
                    var buf = new byte[8];
                    using (var fs = File.OpenRead(outpath)) fs.Read(buf, 0, 8);
                    bool png = buf[0] == 0x89 && buf[1] == 0x50 && buf[2] == 0x4E && buf[3] == 0x47;
                    if (png) ok++;
                    else { bad++; Console.WriteLine("  BAD (no PNG magic): " + entry.Name + " -> " + outpath); }
                }
                catch (Exception ex)
                {
                    bad++;
                    Console.WriteLine("  FAIL " + entry.Name + ": " + ex.GetType().Name + ": " + ex.Message);
                    if (File.Exists(outpath)) try { File.Delete(outpath); } catch { }
                }
            }
            Console.WriteLine("[DONE] ok=" + ok + " bad=" + bad);
            return bad == 0 ? 0 : 4;
        }
    }
}
