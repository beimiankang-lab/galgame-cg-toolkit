using System;
using System.IO;
using System.Linq;
using System.Reflection;
using GameRes;
using GameRes.Formats.KiriKiri;

// 用指定 scheme 解密单个条目并 dump 明文到文件。
// 用法: cx_dump.exe <xp3> <schemeSubstr> <ofs> <size> <adler_hex> <outpath>
class CxDump
{
    static MethodInfo dec;
    static void Main(string[] args)
    {
        string xp3path = args[0];
        string schemeName = args[1];
        long off = long.Parse(args[2]);
        int size = int.Parse(args[3]);
        uint adler = Convert.ToUInt32(args[4], 16);
        string outpath = args[5];

        using (var s = File.OpenRead(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "GameData", "Formats.dat")))
            FormatCatalog.Instance.DeserializeScheme(s);
        var xp3 = FormatCatalog.Instance.ArcFormats.FirstOrDefault(a => a is Xp3Opener) as Xp3Opener;
        var scheme = xp3.Scheme as Xp3Scheme;
        dec = typeof(CxEncryption).GetMethod("Decode", BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);
        var kv = scheme.KnownSchemes.FirstOrDefault(k=>k.Key.IndexOf(schemeName,StringComparison.OrdinalIgnoreCase)>=0 && k.Value is CxEncryption);
        if(kv.Value==null){ Console.WriteLine("scheme not found: "+schemeName); return; }
        var e = kv.Value as CxEncryption;
        e.Init(null);

        byte[] buf = new byte[size];
        using (var fs = File.OpenRead(xp3path)) { fs.Position = off; int n=0; while(n<size){int r=fs.Read(buf,n,size-n); if(r==0)break; n+=r;} }
        dec.Invoke(e, new object[]{ adler, off, buf, 0, buf.Length });
        File.WriteAllBytes(outpath, buf);
        Console.WriteLine("scheme="+kv.Key+" wrote="+outpath+" size="+buf.Length+" head="+BitConverter.ToString(buf,0,16));
    }
}
