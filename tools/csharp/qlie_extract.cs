using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;
using GameRes;
using GameRes.Formats;
using GameRes.Formats.Qlie;

// 用 GARbro 的 PackOpener (QLIE) 强制解包 FilePackVer3.x .pack。
// 用法: qlie_extract.exe <out_dir> <pack1> [pack2 ...]
// 输出每个条目的原始字节（DPNG 需后续 Python 合成）。
class QlieExtract
{
    static object CallStatic(Type t, string name, params object[] args)
    {
        return t.GetMethod(name, BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic)
                .Invoke(null, args);
    }

    static void Main(string[] args)
    {
        string outDir = args[0];
        Directory.CreateDirectory(outDir);
        using (var s = File.OpenRead(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat")))
            FormatCatalog.Instance.DeserializeScheme(s);

        var opener = FormatCatalog.Instance.ArcFormats.FirstOrDefault(a => a is PackOpener) as PackOpener;
        if (opener == null) { Console.WriteLine("NO PackOpener"); return; }

        var known = PackOpener.KnownKeys;
        Console.WriteLine("QLIE KnownKeys count=" + known.Count);

        foreach (var path in args.Skip(1))
        {
            string gameRoot = Path.GetFullPath(Path.Combine(Path.GetDirectoryName(path), ".."));
            // 尝试从 exe 资源取 game key，注入所有可能的 title 键
            foreach (var exe in Directory.GetFiles(gameRoot, "*.exe"))
            {
                try
                {
                    var key = PackOpener.GetKeyDataFromExe(exe);
                    if (key != null && key.Length > 0)
                    {
                        string title = Path.GetFileNameWithoutExtension(exe);
                        if (!known.ContainsKey(title)) known[title] = key;
                    }
                }
                catch { }
            }

            ArcFile arc;
            try
            {
                arc = opener.TryOpen(new ArcView(path));
            }
            catch (Exception ex)
            {
                Console.WriteLine("OPEN FAIL " + Path.GetFileName(path) + " : " + ex.GetType().Name + " " + ex.Message);
                continue;
            }
            if (arc == null) { Console.WriteLine("OPEN NULL " + Path.GetFileName(path)); continue; }

            string sub = Path.Combine(outDir, Path.GetFileNameWithoutExtension(path));
            Directory.CreateDirectory(sub);
            int ok = 0, fail = 0, img = 0;
            foreach (var entry in arc.Dir)
            {
                string name = entry.Name.Replace('/', '_').Replace('\\', '_');
                if (name.Length == 0) name = "noname_" + ok;
                string dst = Path.Combine(sub, name);
                try
                {
                    using (var input = arc.OpenEntry(entry))
                    using (var ms = new MemoryStream())
                    {
                        input.CopyTo(ms);
                        var data = ms.ToArray();
                        if (data.Length == 0) { fail++; continue; }
                        // 判断是否图片类：扩展名或 magic
                        string ext = Path.GetExtension(entry.Name).ToLowerInvariant();
                        bool isImg = ext == ".png" || ext == ".bmp" || ext == ".jpg" || ext == ".jpeg" || ext == ".gif"
                            || (data.Length >= 4 && (data[0]==0x89 && data[1]=='P') )
                            || (data.Length >= 4 && data[0]=='D' && data[1]=='P' && data[2]=='N' && data[3]=='G')
                            || (data.Length >= 4 && data[0]=='B' && data[1]=='M');
                        if (!isImg) continue;
                        // 保留原始目录结构（替换非法字符，防路径穿越）
                        string safeName = entry.Name.Replace('/', '\\');
                        foreach (var bad in new char[]{':','*','?','"','<','>','|'}) safeName = safeName.Replace(bad, '_');
                        safeName = safeName.Replace("..", "_");
                        dst = Path.Combine(sub, safeName);
                        Directory.CreateDirectory(Path.GetDirectoryName(dst));
                        File.WriteAllBytes(dst, data);
                        img++; ok++;
                    }
                }
                catch (Exception ex)
                {
                    fail++;
                    if (fail <= 5) Console.WriteLine("  FAIL " + entry.Name + " : " + ex.Message);
                }
            }
            Console.WriteLine("DONE " + Path.GetFileName(path) + " entries=" + arc.Dir.Count + " img=" + img + " ok=" + ok + " fail=" + fail);
        }
    }
}
