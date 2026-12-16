using System;
using System.IO;
using System.Linq;
using System.Reflection;
using GameRes;
using GameRes.Formats.KiriKiri;

// Full extractor for 少女领域 (Otome＊Domain) data.xp3.
// Reads decompressed bytes prepared by Python (otome_prep_all.py) plus a
// companion .meta (adler_hex / relative name), then applies the correct
// two-phase CxEncryption.Decrypt (base-offset split), which is what GARbro
// actually calls -- NOT the raw Decode entry point.
class OtomeExtract
{
    static void Main(string[] args)
    {
        string indir = args[0];
        string outdir = args[1];
        string schemeName = args.Length > 2 ? args[2] : "Domain";
        Directory.CreateDirectory(outdir);

        using (var s = File.OpenRead(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat")))
            FormatCatalog.Instance.DeserializeScheme(s);
        var xp3 = FormatCatalog.Instance.ArcFormats.FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        var scheme = xp3.Scheme as Xp3Scheme;
        var kv = scheme.KnownSchemes.FirstOrDefault(k => k.Key.IndexOf(schemeName, StringComparison.OrdinalIgnoreCase) >= 0 && k.Value is CxEncryption);
        if (kv.Value == null) { Console.WriteLine("scheme not found: " + schemeName); return; }
        var crypt = kv.Value as CxEncryption;
        crypt.Init(null);
        Console.WriteLine("scheme=" + kv.Key);

        string[] files = Directory.GetFiles(indir, "*.bin");
        int ok = 0;
        foreach (var f in files)
        {
            string stem = Path.GetFileNameWithoutExtension(f);
            string metaPath = Path.Combine(indir, stem + ".meta");
            if (!File.Exists(metaPath)) { Console.WriteLine("no meta for " + stem); continue; }
            string[] meta = File.ReadAllLines(metaPath);
            uint adler = Convert.ToUInt32(meta[0], 16);
            string rel = meta[1].Replace('/', Path.DirectorySeparatorChar);
            byte[] buf = File.ReadAllBytes(f);
            try
            {
                var ent = new Xp3Entry { Hash = adler };
                crypt.Decrypt(ent, 0, buf, 0, buf.Length);
            }
            catch (Exception ex) { Console.WriteLine("ERR " + rel + " " + ex.Message); continue; }
            string outpath = Path.Combine(outdir, rel);
            Directory.CreateDirectory(Path.GetDirectoryName(outpath));
            File.WriteAllBytes(outpath, buf);
            ok++;
        }
        Console.WriteLine("WROTE " + ok + "/" + files.Length);
    }
}
