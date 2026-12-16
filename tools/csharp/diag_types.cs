// 诊断 xp3 归档条目的 Type 分布
// 编译：csc /out:diag_types.exe /r:GameRes.dll /r:ArcFormats.dll diag_types.cs
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using GameRes;
using GameRes.Formats;
using GameRes.Formats.KiriKiri;

class Diag
{
    static int Main(string[] args)
    {
        if (args.Length < 2)
        {
            Console.WriteLine("Usage: diag_types.exe <xp3> <title>");
            return 1;
        }
        string path = args[0], title = args[1];
        string formatsDat = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat");
        using (Stream s = File.OpenRead(formatsDat))
            FormatCatalog.Instance.DeserializeScheme(s);

        var catalog = FormatCatalog.Instance;
        var opener = catalog.ArcFormats.FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        var scheme = opener == null ? null : opener.Scheme as Xp3Scheme;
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

        using (var view = new ArcView(path))
        {
            ArcFile arc = opener.TryOpen(view);
            if (arc == null) { Console.WriteLine("TryOpen null"); return 3; }
            Console.WriteLine("entries=" + arc.Dir.Count);
            var groups = arc.Dir.GroupBy(e => e.Type ?? "<null>");
            foreach (var g in groups.OrderByDescending(g => g.Count()))
            {
                Console.WriteLine("  type={0,-16} count={1}", g.Key, g.Count());
                foreach (var e in g.Take(5))
                    Console.WriteLine("       " + e.Name);
            }
        }
        return 0;
    }
}
