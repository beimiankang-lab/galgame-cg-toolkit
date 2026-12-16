using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;
using GameRes;
using GameRes.Formats;
using GameRes.Formats.Musica;

// 用 GARbro 的 PazOpener 解包 PAZ；按 signature 强制选择 scheme（绕过游戏 exe 名匹配）。
class PazExtract
{
    static void SetField(object obj, string name, object val)
    {
        var t = obj.GetType();
        while (t != null)
        {
            var f = t.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly);
            if (f != null) { f.SetValue(obj, val); return; }
            t = t.BaseType;
        }
    }

    static void Main(string[] args)
    {
        // args: <out_dir> <paz1> [paz2 ...]
        string outDir = args[0];
        Directory.CreateDirectory(outDir);
        using (var s = File.OpenRead(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat")))
            FormatCatalog.Instance.DeserializeScheme(s);

        var pazOpener = FormatCatalog.Instance.ArcFormats.FirstOrDefault(a => a is PazOpener) as PazOpener;
        if (pazOpener == null) { Console.WriteLine("NO PazOpener"); return; }
        var scheme = pazOpener.Scheme as MusicaScheme;
        Console.WriteLine("schemes=" + scheme.KnownSchemes.Count + " titles=" + scheme.KnownTitles.Count);

        foreach (var path in args.Skip(1))
        {
            uint sig;
            using (var fs = File.OpenRead(path))
            {
                var b = new byte[4];
                fs.Read(b, 0, 4);
                sig = BitConverter.ToUInt32(b, 0);
            }
            if (!scheme.KnownSchemes.ContainsKey(sig))
            {
                Console.WriteLine("SKIP unknown sig 0x" + sig.ToString("X8") + " " + path);
                continue;
            }
            var arcScheme = scheme.KnownSchemes[sig];
            // 把该 scheme 设为所有 title 的入口，使 QueryEncryption 能通过 game map 命中
            string arcBase = Path.GetFileNameWithoutExtension(path).ToLowerInvariant();
            if (!arcScheme.ArcKeys.ContainsKey(arcBase))
            {
                Console.WriteLine("SKIP no arc key 'bg' etc for " + path + " (basename=" + arcBase + ")");
                continue;
            }
            Console.WriteLine("OPEN " + Path.GetFileName(path) + " sig=0x" + sig.ToString("X8") + " ver=" + arcScheme.Version);

            ArcFile arc;
            try
            {
                var view = new ArcView(path);
                arc = pazOpener.TryOpen(view);
            }
            catch (Exception ex)
            {
                Console.WriteLine("  TryOpen failed: " + ex.GetType().Name + " " + ex.Message);
                continue;
            }
            if (arc == null) { Console.WriteLine("  TryOpen returned null"); continue; }

            int ok = 0, fail = 0;
            string sub = Path.Combine(outDir, Path.GetFileNameWithoutExtension(path));
            Directory.CreateDirectory(sub);
            foreach (var entry in arc.Dir)
            {
                string name = entry.Name;
                // 只取图片类
                string ext = Path.GetExtension(name).ToLowerInvariant();
                if (ext != ".png" && ext != ".bmp" && ext != ".jpg" && ext != ".jpeg" && ext != ".gif")
                    continue;
                string safe = name.Replace('/', '_').Replace('\\', '_');
                string dst = Path.Combine(sub, safe);
                try
                {
                    using (var input = arc.OpenEntry(entry))
                    using (var output = File.Create(dst))
                        input.CopyTo(output);
                    // 基本有效性检查
                    var fi = new FileInfo(dst);
                    if (fi.Length < 16) { fi.Delete(); throw new Exception("too small"); }
                    ok++;
                }
                catch (Exception ex)
                {
                    fail++;
                    if (fail <= 5) Console.WriteLine("  FAIL " + name + " : " + ex.Message);
                }
            }
            Console.WriteLine("  => ok=" + ok + " fail=" + fail);
        }
    }
}
