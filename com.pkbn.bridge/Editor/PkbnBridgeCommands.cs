using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PKBN.Bridge
{
    public static class PkbnBridgeCommands
    {
        private const string GreyboxRoot = "Assets/_Greybox";
        private const string ShotDir = "Logs/pkbn";

        [PkbnCommand("compile")]
        public static string CompileCheckJson(string _payload)
        {
            var report = new PkbnReport("compile");
            bool failed = EditorUtility.scriptCompilationFailed;
            report.AddCheck("compile", failed ? "fail" : "pass", failed ? 1 : 0);
            return report.ToJson();
        }

        /// <summary>Batchmode entry point: -executeMethod PKBN.Bridge.PkbnBridgeCommands.CompileCheck</summary>
        public static void CompileCheck()
        {
            Debug.Log(CompileCheckJson("{}"));
            if (EditorUtility.scriptCompilationFailed)
            {
                EditorApplication.Exit(1);
            }
        }

        /// <summary>Batchmode entry point: -executeMethod PKBN.Bridge.PkbnBridgeCommands.ValidateProject</summary>
        public static void ValidateProject()
        {
            var report = new PkbnReport("validate");
            int missing = 0;
            foreach (var guid in AssetDatabase.FindAssets("t:Prefab"))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var go = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (go == null) continue;
                missing += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go);
            }
            report.AddCheck("missing_scripts", missing > 0 ? "fail" : "pass", missing);
            Debug.Log(report.ToJson());
            if (!report.ok) EditorApplication.Exit(1);
        }

        /// <summary>Batchmode entry point: -executeMethod PKBN.Bridge.PkbnBridgeCommands.BuildWin64</summary>
        public static void BuildWin64()
        {
            Directory.CreateDirectory("Builds/Win64");
            var scenes = EditorBuildSettings.scenes;
            var paths = Array.ConvertAll(Array.FindAll(scenes, s => s.enabled), s => s.path);
            var res = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = paths,
                locationPathName = "Builds/Win64/Game.exe",
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None
            });

            var report = new PkbnReport("build");
            bool ok = res.summary.result == BuildResult.Succeeded;
            report.AddCheck("build_win64", ok ? "pass" : "fail", res.summary.totalErrors,
                $"{res.summary.totalSize / (1024f * 1024f):F1} MB");
            Debug.Log(report.ToJson());
            if (!ok) EditorApplication.Exit(1);
        }

        private static string GetArg(string name)
        {
            var args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, name);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : null;
        }

        private static void FailShot(string message)
        {
            var report = new PkbnReport("shot");
            report.AddCheck("capture_512", "fail", 1, message);
            Debug.LogError(report.ToJson());
            EditorApplication.Exit(1);
        }

        /// <summary>Orthographic camera straight above the scene, framing every renderer.</summary>
        private static Camera CreateTopCamera(Scene scene)
        {
            var renderers = new List<MeshRenderer>();
            foreach (var root in scene.GetRootGameObjects()) renderers.AddRange(root.GetComponentsInChildren<MeshRenderer>());
            if (renderers.Count == 0) return null;
            var bounds = renderers[0].bounds;
            foreach (var r in renderers) bounds.Encapsulate(r.bounds);

            var cam = new GameObject("PKBN_ShotCam").AddComponent<Camera>();
            cam.orthographic = true;
            cam.orthographicSize = Mathf.Max(bounds.extents.x, bounds.extents.z, 1f);
            cam.nearClipPlane = 0.1f;
            cam.farClipPlane = bounds.size.y + 20f;
            cam.transform.position = new Vector3(bounds.center.x, bounds.max.y + 10f, bounds.center.z);
            cam.transform.rotation = Quaternion.Euler(90f, 0f, 0f);
            RenderSettings.fog = false; // Fog hides the ground from this height; the scene is never saved.
            return cam;
        }

        /// <summary>
        /// Batchmode entry point (must NOT use -nographics):
        /// CaptureShot -pkbnScene Assets/.../X.unity -pkbnView top|player
        /// </summary>
        public static void CaptureShot()
        {
            string scenePath = GetArg("-pkbnScene");
            string view = GetArg("-pkbnView") ?? "top";
            if (string.IsNullOrEmpty(scenePath) || !File.Exists(scenePath))
            {
                FailShot($"Scene not found: '{scenePath}'");
                return;
            }
            var scene = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            if (!scene.IsValid() || SceneManager.GetActiveScene().path != scenePath)
            {
                FailShot($"Could not open scene: '{scenePath}'");
                return;
            }

            Directory.CreateDirectory(ShotDir);
            string outPath = Path.Combine(ShotDir, "shot.png");
            Camera cam = view == "player" ? Camera.main : CreateTopCamera(scene);
            if (cam == null && view == "player")
            {
                foreach (var root in scene.GetRootGameObjects())
                {
                    cam = root.GetComponentInChildren<Camera>();
                    if (cam != null) break;
                }
            }
            if (cam == null)
            {
                FailShot($"Nothing to capture for view '{view}' in '{scenePath}'");
                return;
            }

            const int size = 512;
            var rt = new RenderTexture(size, size, 24);
            var prev = cam.targetTexture;
            cam.targetTexture = rt;
            var tex = new Texture2D(size, size, TextureFormat.RGB24, false);
            cam.Render();
            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, size, size), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outPath, tex.EncodeToPNG());
            cam.targetTexture = prev;
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(tex);

            var report = new PkbnReport("shot");
            report.AddCheck("capture_512", "pass", 0, $"{scenePath} [{view}] -> {outPath}");
            Debug.Log(report.ToJson());
        }

        [Serializable]
        private class GreyboxBlock
        {
            public string id;
            public float[] pos;
            public float[] size;
        }

        [Serializable]
        private class GreyboxGround
        {
            public float[] size;
        }

        [Serializable]
        private class GreyboxSpec
        {
            public string scene;
            public GreyboxGround ground;
            public GreyboxBlock[] blocks;
        }

        [PkbnCommand("greybox.apply")]
        public static string ApplyGreyboxJson(string payloadJson)
        {
            var spec = JsonUtility.FromJson<GreyboxSpec>(payloadJson);
            var report = new PkbnReport("greybox.apply");
            if (spec == null || string.IsNullOrEmpty(spec.scene))
            {
                report.AddCheck("spec", "fail", 1, "Invalid greybox JSON spec");
                return report.ToJson();
            }

            Directory.CreateDirectory(GreyboxRoot);
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var root = new GameObject($"GB_{spec.scene}");

            if (spec.ground != null && spec.ground.size != null && spec.ground.size.Length >= 2)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube);
                g.name = "Ground";
                g.transform.SetParent(root.transform);
                g.transform.position = new Vector3(0, -0.5f, 0);
                g.transform.localScale = new Vector3(spec.ground.size[0], 1f, spec.ground.size[1]);
            }

            int count = 0;
            if (spec.blocks != null)
            {
                foreach (var b in spec.blocks)
                {
                    if (b.pos == null || b.pos.Length < 3 || b.size == null || b.size.Length < 3) continue;
                    var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    go.name = string.IsNullOrEmpty(b.id) ? $"Block_{count}" : b.id;
                    go.transform.SetParent(root.transform);
                    go.transform.localScale = new Vector3(b.size[0], b.size[1], b.size[2]);
                    go.transform.position = new Vector3(b.pos[0], b.pos[1] + b.size[1] * 0.5f, b.pos[2]);
                    count++;
                }
            }

            string scenePath = $"{GreyboxRoot}/{spec.scene}.unity";
            EditorSceneManager.SaveScene(scene, scenePath);
            AssetDatabase.Refresh();
            report.AddCheck("greybox_blocks", "pass", count, scenePath);
            return report.ToJson();
        }
    }
}
