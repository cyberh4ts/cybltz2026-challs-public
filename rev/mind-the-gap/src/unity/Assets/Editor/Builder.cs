using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

// Headless build entry point: Unity -batchmode -executeMethod Builder.Build
public static class Builder
{
    const string ScenePath = "Assets/Scenes/Main.unity";

    public static void Build()
    {
        // The scene only supplies a camera, a light and the default skybox; Game.cs does the rest.
        var scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
        Directory.CreateDirectory("Assets/Scenes");
        EditorSceneManager.SaveScene(scene, ScenePath);

        EncodeFlag();

        PlayerSettings.companyName = "CYBERBLITZ";
        PlayerSettings.productName = "MindTheGap";
        PlayerSettings.SetScriptingBackend(BuildTargetGroup.Standalone, ScriptingImplementation.Mono2x);
        PlayerSettings.SetManagedStrippingLevel(BuildTargetGroup.Standalone, ManagedStrippingLevel.Disabled);
        PlayerSettings.stripEngineCode = false;
        PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
        PlayerSettings.defaultScreenWidth = 1280;
        PlayerSettings.defaultScreenHeight = 720;
        PlayerSettings.resizableWindow = true;

        bool ok = BuildOne(BuildTarget.StandaloneWindows64, "../build/windows/MindTheGap.exe")
               && BuildOne(BuildTarget.StandaloneLinux64, "../build/linux/MindTheGap.x86_64");
        EditorApplication.Exit(ok ? 0 : 1);
    }

    // Turn the plain bars from gen_flag.py into Assets/Resources/flag.bytes. Every bar
    // endpoint is pushed backwards through a randomly chosen link of the same transform
    // chain that Flag.Reveal() rebuilds at runtime.
    static void EncodeFlag()
    {
        var bars = new List<Vector3>();
        float width = 0f;
        foreach (var line in File.ReadAllLines("../bars.txt"))
        {
            var p = line.Split(' ');
            var bar = new Vector3(int.Parse(p[0]), int.Parse(p[1]), int.Parse(p[2]));
            bars.Add(bar);
            width = Mathf.Max(width, bar.x + bar.z);
        }

        var root = new GameObject("EncodeRoot");
        var frames = Flag.BuildFrames(root.transform);
        var rng = new System.Random(bars.Count);
        float worst = 0f;
        Directory.CreateDirectory("Assets/Resources");
        using (var w = new BinaryWriter(File.Create("Assets/Resources/flag.bytes")))
        {
            w.Write(bars.Count);
            foreach (var bar in bars)
            {
                float y = (bar.y + 0.5f) * Flag.Pixel;
                var ends = new[]
                {
                    new Vector3((bar.x - width / 2f) * Flag.Pixel, y, 0f),
                    new Vector3((bar.x + bar.z - width / 2f) * Flag.Pixel, y, 0f),
                };
                foreach (var end in ends)
                {
                    int f = rng.Next(frames.Length);
                    Vector3 local = frames[f].InverseTransformPoint(end);
                    worst = Mathf.Max(worst, Vector3.Distance(frames[f].TransformPoint(local), end));
                    w.Write((byte)f);
                    w.Write(local.x); w.Write(local.y); w.Write(local.z);
                }
            }
        }
        Object.DestroyImmediate(root);
        AssetDatabase.ImportAsset("Assets/Resources/flag.bytes");
        Debug.Log("FLAG encoded " + bars.Count + " bars, worst round-trip error " + worst.ToString("G3") + " m");
    }

    static bool BuildOne(BuildTarget target, string path)
    {
        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = new[] { ScenePath },
            locationPathName = path,
            target = target,
            options = BuildOptions.None,
        });
        Debug.Log("BUILD " + target + ": " + report.summary.result);
        return report.summary.result == BuildResult.Succeeded;
    }
}
