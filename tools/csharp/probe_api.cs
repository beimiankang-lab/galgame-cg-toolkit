using System;using System.Linq;using System.Reflection;using GameRes.Formats.KiriKiri;
class P{static void Main(){
 var t=typeof(CxEncryption);
 foreach(var m in t.GetMethods(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))
   Console.WriteLine(m);
 foreach(var f in t.GetFields(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))
   Console.WriteLine("FIELD "+f.FieldType.Name+" "+f.Name);
}}