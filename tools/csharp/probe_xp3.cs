// probe_xp3.cs — verify that GARbroMod's Xp3Opener can be driven directly
// from C# with the game-title mapping injected, bypassing CLI title matching.
// Compile with .NET Framework 4.x csc (C# 5), referencing GARbroMod DLLs.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using GameRes;
using GameRes.Formats;
using GameRes.Formats.KiriKiri;

class Probe
{
    static void Main(string[] args)
    {
        // argv[0] = path to .xp3, argv[1] = game title key in Formats.dat,
        // argv[2] = optional output path for the first decrypted image
        string path = args.Length > 0 ? args[0]
            : @"D:\Galgame\Riddle Joker\evimage.xp3";
        string title = args.Length > 1 ? args[1] : "Riddle Joker";

        // 1. Load schemes / game map from Formats.dat
        string dataDir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData");
        string formatsDat = Path.Combine(dataDir, "Formats.dat");
        using (Stream s = File.OpenRead(formatsDat))
            FormatCatalog.Instance.DeserializeScheme(s);
        Console.WriteLine("[ok] Formats.dat loaded from " + formatsDat);

        var catalog = FormatCatalog.Instance;
        var opener = catalog.ArcFormats
            .FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        if (opener == null) { Console.WriteLine("[FAIL] no Xp3Opener"); return; }

        var scheme = opener.Scheme as Xp3Scheme;
        Console.WriteLine("[ok] KnownSchemes count = " + scheme.KnownSchemes.Count);
        ICrypt crypt;
        if (!scheme.KnownSchemes.TryGetValue(title, out crypt))
        {
            Console.WriteLine("[FAIL] scheme not found: " + title);
            Console.WriteLine("     available similar: " + string.Join(", ",
                scheme.KnownSchemes.Keys.Where(k => k.Contains("Riddle") || k.Contains("Stella") || k.Contains("Senren")).ToArray()));
            return;
        }
        Console.WriteLine("[ok] crypt for '" + title + "' = " + crypt.GetType().FullName);

        // 2. Inject game-map alias so GuessCryptAlgorithm() resolves our title
        //    from the archive's file name, without touching the real archive dir.
        var mapField = typeof(FormatCatalog).GetField("m_game_map",
            BindingFlags.Instance | BindingFlags.NonPublic);
        var gameMap = (Dictionary<string, string>)mapField.GetValue(catalog);
        string alias = Path.GetFileName(path); // e.g. "evimage.xp3"
        gameMap[alias] = title;
        Console.WriteLine("[ok] gameMap['" + alias + "'] = '" + title + "'");

        // 3. Belt-and-suspenders: hook ParametersRequest. If QueryCryptAlgorithm
        //    is reached anyway, force our crypt into the options.
        catalog.ParametersRequest += delegate(object sender, ParametersRequestEventArgs e)
        {
            e.InputResult = true;
            e.Options = new Xp3Options { Scheme = crypt };
        };

        // 4. Open archive directly via Xp3Opener.TryOpen (no CLI title scan).
        using (var view = new ArcView(path))
        {
            Console.WriteLine("[ok] ArcView: " + view.MaxOffset + " bytes");
            ArcFile arc = null;
            try { arc = opener.TryOpen(view); }
            catch (Exception ex)
            {
                Console.WriteLine("[FAIL] TryOpen threw: " + ex.GetType().Name + ": " + ex.Message);
                Console.WriteLine(ex.StackTrace);
                return;
            }
            if (arc == null)
            {
                Console.WriteLine("[FAIL] TryOpen returned null; LastError=" +
                    (catalog.LastError == null ? "<null>" : catalog.LastError.ToString()));
                return;
            }
            Console.WriteLine("[ok] ArcFile opened, entries = " + arc.Dir.Count);

            // 5. Read the first image entry and check for PNG magic
            var images = arc.Dir.Where(e => e.Type == "image").ToList();
            Console.WriteLine("[ok] image entries = " + images.Count);
            var candidates = images.Count > 0 ? images : arc.Dir.ToList();
            foreach (var entry in candidates.Take(5))
            {
                var xp3e = entry as Xp3Entry;
                Console.WriteLine("  entry: " + entry.Name + " off=" + entry.Offset +
                    " size=" + entry.Size +
                    " hash=" + (xp3e != null ? xp3e.Hash.ToString("X8") : "n/a") +
                    " enc=" + (xp3e != null ? xp3e.IsEncrypted.ToString() : "n/a") +
                    " type=" + entry.Type);
                try
                {
                    using (var st = arc.OpenEntry(entry))
                    {
                        var buf = new byte[32];
                        int n = st.Read(buf, 0, buf.Length);
                        Console.Write("    first bytes: ");
                        for (int i = 0; i < n; i++) Console.Write(buf[i].ToString("X2") + " ");
                        Console.WriteLine();
                        bool png = n >= 8 && buf[0] == 0x89 && buf[1] == 0x50 &&
                                   buf[2] == 0x4E && buf[3] == 0x47;
                        Console.WriteLine(png ? "    >>> PNG MAGIC FOUND <<<" : "    (not png)");
                        if (png && args.Length > 2)
                        {
                            // Open a fresh stream: the one above is non-seekable
                            // (Xp3Stream), so re-open from the start to write all.
                            using (var st2 = arc.OpenEntry(entry))
                            using (var ms = new MemoryStream())
                            {
                                st2.CopyTo(ms);
                                File.WriteAllBytes(args[2], ms.ToArray());
                                Console.WriteLine("    wrote " + ms.Length + " bytes to " + args[2]);
                            }
                        }
                    }
                }
                catch (Exception ex)
                {
                    Console.WriteLine("    [FAIL] OpenEntry: " + ex.GetType().Name + ": " + ex.Message);
                }
            }
        }
    }
}
