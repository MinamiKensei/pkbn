using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Reflection;
using System.Text;
using System.Threading;
using UnityEditor;
using UnityEngine;

namespace PKBN.Bridge
{
    /// <summary>
    /// Opt-in loopback-only HTTP server (127.0.0.1) so PKBN CLI executes inside an open Editor.
    /// Start/Stop via menu: PKBN -> Start Live Bridge / Stop Live Bridge.
    /// </summary>
    public static class PkbnLiveServer
    {
        private const int DefaultPort = 17890;
        private static HttpListener _listener;
        private static Thread _thread;
        private static readonly ConcurrentQueue<Action> MainQueue = new ConcurrentQueue<Action>();
        private static readonly Dictionary<string, MethodInfo> Commands = new Dictionary<string, MethodInfo>();

        [Serializable]
        private class Envelope
        {
            public string command;
            public string payload;
        }

        [MenuItem("PKBN/Start Live Bridge")]
        public static void Start()
        {
            if (_listener != null && _listener.IsListening) return;
            DiscoverCommands();
            _listener = new HttpListener();
            _listener.Prefixes.Add($"http://127.0.0.1:{DefaultPort}/");
            _listener.Start();
            EditorApplication.update += PumpMainThread;
            _thread = new Thread(ListenLoop) { IsBackground = true };
            _thread.Start();
            Debug.Log($"[PKBN] Live bridge listening on http://127.0.0.1:{DefaultPort}/pkbn ({Commands.Count} command(s))");
        }

        [MenuItem("PKBN/Stop Live Bridge")]
        public static void Stop()
        {
            EditorApplication.update -= PumpMainThread;
            if (_listener != null)
            {
                try { _listener.Stop(); _listener.Close(); } catch { }
                _listener = null;
            }
            Debug.Log("[PKBN] Live bridge stopped.");
        }

        private static void DiscoverCommands()
        {
            Commands.Clear();
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type[] types;
                try { types = asm.GetTypes(); } catch { continue; }
                foreach (var t in types)
                {
                    foreach (var m in t.GetMethods(BindingFlags.Public | BindingFlags.Static))
                    {
                        var attr = m.GetCustomAttribute<PkbnCommandAttribute>();
                        if (attr != null) Commands[attr.Name] = m;
                    }
                }
            }
        }

        private static void PumpMainThread()
        {
            while (MainQueue.TryDequeue(out var action))
            {
                try { action(); } catch (Exception ex) { Debug.LogException(ex); }
            }
        }

        private static void ListenLoop()
        {
            while (_listener != null && _listener.IsListening)
            {
                HttpListenerContext ctx;
                try { ctx = _listener.GetContext(); } catch { break; }
                string body;
                using (var reader = new StreamReader(ctx.Request.InputStream, Encoding.UTF8))
                    body = reader.ReadToEnd();

                var env = JsonUtility.FromJson<Envelope>(body);
                string responseJson = null;
                var done = new ManualResetEventSlim(false);

                MainQueue.Enqueue(() =>
                {
                    try
                    {
                        if (env != null && !string.IsNullOrEmpty(env.command) && Commands.TryGetValue(env.command, out var m))
                        {
                            var res = m.Invoke(null, new object[] { env.payload ?? "{}" });
                            responseJson = res as string ?? new PkbnReport(env.command).ToJson();
                        }
                        else
                        {
                            var rep = new PkbnReport(env?.command ?? "unknown");
                            rep.AddCheck("command", "fail", 1, $"Unknown command: {env?.command}");
                            responseJson = rep.ToJson();
                        }
                    }
                    catch (Exception ex)
                    {
                        var rep = new PkbnReport(env?.command ?? "error");
                        rep.AddCheck("exception", "fail", 1, ex.Message);
                        responseJson = rep.ToJson();
                    }
                    finally { done.Set(); }
                });

                done.Wait(TimeSpan.FromSeconds(15));
                byte[] bytes = Encoding.UTF8.GetBytes(responseJson ?? "{\"ok\":false,\"command\":\"timeout\"}");
                ctx.Response.ContentType = "application/json; charset=utf-8";
                ctx.Response.ContentLength64 = bytes.Length;
                try { ctx.Response.OutputStream.Write(bytes, 0, bytes.Length); ctx.Response.Close(); } catch { }
            }
        }
    }
}
