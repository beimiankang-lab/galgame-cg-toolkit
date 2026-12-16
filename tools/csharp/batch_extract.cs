// batch_extract.cs — bulk-extract XP3 archives by injecting the game-title mapping.
// Compile with .NET Framework 4.x csc (C# 5), referencing GARbroMod DLLs.
// Usage: batch_extract.exe <xp3_path> <title_key> <output_dir> [image|all]
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using GameRes;
using GameRes.Formats;
using GameRes.Formats.KiriKiri;

class BatchExtract
{
    static int Main(string[] args)
    {
        if (args.Length < 3)
        {
            Console.WriteLine("Usage: batch_extract.exe <xp3_path> <title_key> <output_dir> [image|all] [max_count]");
            Console.WriteLine("  e.g. batch_extract.exe \"D:\\Galgame\\Riddle Joker\\evimage.xp3\" \"Riddle Joker\" \"D:\\Galgame\\CG\\RJ\" image 3");
            return 2;
        }
        string path = args[0], title = args[1], outDir = args[2];
        string filter = args.Length > 3 ? args[3] : "image";
        int maxCount = args.Length > 4 ? int.Parse(args[4]) : int.MaxValue;

        // 1) Load schemes / game map from Formats.dat (schemes for all 3 games are already there)
        string formatsDat = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat");
        using (Stream s = File.OpenRead(formatsDat))
            FormatCatalog.Instance.DeserializeScheme(s);

        var catalog = FormatCatalog.Instance;
        var opener = catalog.ArcFormats.FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        if (opener == null) { Console.WriteLine("[FAIL] no Xp3Opener"); return 1; }
        var scheme = opener.Scheme as Xp3Scheme;
        ICrypt crypt;
        if (!scheme.KnownSchemes.TryGetValue(title, out crypt))
        {
            Console.WriteLine("[FAIL] scheme not found: " + title);
            return 1;
        }
        Console.WriteLine("[ok] scheme: " + title + " -> " + crypt.GetType().Name);

        // 2) Inject game-map alias from the archive's file name so title matching succeeds
        var gm = (Dictionary<string, string>)typeof(FormatCatalog)
            .GetField("m_game_map", BindingFlags.Instance | BindingFlags.NonPublic)
            .GetValue(catalog);
        gm[Path.GetFileName(path)] = title;

        // 3) Fallback: respond to ParametersRequest with the chosen crypt
        catalog.ParametersRequest += delegate(object sender, ParametersRequestEventArgs e)
        {
            e.InputResult = true;
            e.Options = new Xp3Options { Scheme = crypt };
        };

        // 4) Open and extract
        Directory.CreateDirectory(outDir);
        using (var view = new ArcView(path))
        {
            ArcFile arc;
            try { arc = opener.TryOpen(view); }
            catch (Exception ex) { Console.WriteLine("[FAIL] TryOpen: " + ex); return 1; }
            if (arc == null)
            {
                Console.WriteLine("[FAIL] TryOpen null; LastError=" + catalog.LastError);
                return 1;
            }
            Console.WriteLine("[ok] entries=" + arc.Dir.Count);

            var entries = arc.Dir.Where(e => filter == "all" || e.Type == "image")
                                 .OrderBy(e => e.Offset).Take(maxCount).ToList();
            int done = 0, failed = 0;
            foreach (var e in entries)
            {
                // sanitize relative path from archive
                string rel = e.Name.Replace('\\', '/');
                string full = Path.Combine(outDir, rel);
                string dir = Path.GetDirectoryName(full);
                try
                {
                    if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                    using (var st = arc.OpenEntry(e))
                    using (var fs = File.Create(full))
                        st.CopyTo(fs);
                    ++done;
                }
                catch (Exception ex)
                {
                    ++failed;
                    Console.WriteLine("  [SKIP] " + e.Name + " : " + ex.GetType().Name + " " + ex.Message);
                }
                if ((done + failed) % 50 == 0)
                    Console.WriteLine("  progress " + (done + failed) + "/" + entries.Count);
            }
            Console.WriteLine("[DONE] wrote " + done + " files, skipped " + failed + " -> " + outDir);
        }
        return 0;
    }
}
