using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Reflection;
using System.Collections.Generic;
using GameRes;
using GameRes.Formats.KiriKiri;

// Dumps the FULL XP3 schemes (incl. 1024-entry ControlBlock) to JSON files.
class DumpSchemesFull
{
    static string Esc(string s)
    {
        if (s == null) return "null";
        return "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";
    }

    static object Field(object o, string name)
    {
        Type cur = o.GetType();
        while (cur != null && cur != typeof(object))
        {
            var f = cur.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly);
            if (f != null) return f.GetValue(o);
            cur = cur.BaseType;
        }
        return null;
    }

    static string U32Arr(object v)
    {
        if (v == null) return "null";
        var a = (Array)v;
        var sb = new StringBuilder("[");
        for (int i = 0; i < a.Length; i++) { if (i > 0) sb.Append(','); sb.Append(Convert.ToUInt32(a.GetValue(i))); }
        return sb.Append(']').ToString();
    }
    static string ByteArr(object v)
    {
        if (v == null) return "null";
        var a = (Array)v;
        var sb = new StringBuilder("[");
        for (int i = 0; i < a.Length; i++) { if (i > 0) sb.Append(','); sb.Append(Convert.ToByte(a.GetValue(i))); }
        return sb.Append(']').ToString();
    }

    static string DumpCrypt(string title, ICrypt c)
    {
        var sb = new StringBuilder();
        sb.Append("{\n  \"title\": ").Append(Esc(title));
        sb.Append(",\n  \"type\": ").Append(Esc(c == null ? null : c.GetType().FullName));
        if (c != null)
        {
            foreach (var fn in new[] { "m_key1", "m_key2", "m_random_seed", "m_mask", "m_offset", "IndexKey1", "IndexKey2" })
            {
                var v = Field(c, fn);
                if (v != null) sb.Append(",\n  \"").Append(fn).Append("\": ").Append(Convert.ToInt64(v));
            }
            var yk = Field(c, "YuzKey");
            if (yk != null) sb.Append(",\n  \"YuzKey\": ").Append(U32Arr(yk));
            var prolog = Field(c, "PrologOrder");
            var odd = Field(c, "OddBranchOrder");
            var even = Field(c, "EvenBranchOrder");
            if (prolog != null) sb.Append(",\n  \"PrologOrder\": ").Append(ByteArr(prolog));
            if (odd != null) sb.Append(",\n  \"OddBranchOrder\": ").Append(ByteArr(odd));
            if (even != null) sb.Append(",\n  \"EvenBranchOrder\": ").Append(ByteArr(even));
            var cb = Field(c, "m_control_block") ?? Field(c, "ControlBlock") ?? Field(c, "control_block");
            if (cb != null) sb.Append(",\n  \"ControlBlock\": ").Append(U32Arr(cb));
        }
        sb.Append("\n}");
        return sb.ToString();
    }

    static void Main(string[] args)
    {
        string dat = args.Length > 0 ? args[0] : Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat");
        string outdir = args.Length > 1 ? args[1] : AppDomain.CurrentDomain.BaseDirectory;
        using (var s = File.OpenRead(dat))
            FormatCatalog.Instance.DeserializeScheme(s);
        var xp3 = FormatCatalog.Instance.ArcFormats.FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        var scheme = xp3 == null ? null : xp3.Scheme as Xp3Scheme;
        if (scheme == null) { Console.WriteLine("NO Xp3Scheme"); return; }
        var wanted = new[] { "Riddle Joker", "Riddle Joker [Steam]", "Senren＊Banka", "Café Stella to Shinigami no Chou", "Café Stella to Shinigami no Chou [Steam]" };
        foreach (var title in wanted)
        {
            try
            {
                ICrypt c = null;
                scheme.KnownSchemes.TryGetValue(title, out c);
                Console.WriteLine("dumping " + title + " -> " + (c == null ? "null" : c.GetType().FullName));
                var json = DumpCrypt(title, c);
                var safe = title.Replace('＊', '*').Replace(' ', '_').Replace('[', '_').Replace(']', '_').Replace('é', 'e');
                foreach (var ch in System.IO.Path.GetInvalidFileNameChars())
                    safe = safe.Replace(ch, '_');
                var path = Path.Combine(outdir, "scheme_" + safe + ".json");
                File.WriteAllText(path, json, new UTF8Encoding(false));
                Console.WriteLine("wrote " + path + " (" + json.Length + " chars)");
            }
            catch (Exception ex)
            {
                Console.WriteLine("FAILED " + title + ": " + ex.GetType().Name + ": " + ex.Message);
            }
        }
    }
}
