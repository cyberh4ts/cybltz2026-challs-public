using System.Collections.Generic;
using UnityEngine;

// Builds the whole level from primitives at startup. Nothing lives in the scene file.
public class Game : MonoBehaviour
{
    public static Game Instance;

    public int platformCount = 1000;
    public int courseSeed = 2026;
    // Start pad, every step in order, then the goal pad.
    public List<Transform> platforms = new List<Transform>();
    public float revealRadius = 8f;
    public Player player;
    public Flag flag;
    public Vector3 goal;

    // Keep these component types referenced so they are never stripped from a build.
#pragma warning disable 0169
    MeshFilter keepFilter; MeshRenderer keepRenderer; BoxCollider keepBox;
#pragma warning restore 0169

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Boot()
    {
        new GameObject("Game").AddComponent<Game>();
    }

    void Awake()
    {
        Instance = this;

        BuildCourse();

        var cam = Camera.main;
        if (cam == null) cam = new GameObject("Main Camera").AddComponent<Camera>();
        cam.farClipPlane = 2000f;

        if (FindObjectOfType<Light>() == null)
        {
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.transform.rotation = Quaternion.Euler(50, -30, 0);
        }

        player = new GameObject("Player").AddComponent<Player>();
        player.Init(cam, new Vector3(0, 1.5f, 0));

        flag = new GameObject("Flag").AddComponent<Flag>();
        flag.transform.position = goal + new Vector3(0, 1.5f, 14f);
    }

    // One long winding staircase of small pads. Every jump is sized against the default
    // player physics (run 6 m/s, jump 7 m/s, gravity 20 m/s^2) and needs 70-86% of the
    // maximum reach, so each one is fair. There are just a lot of them, and no checkpoints.
    void BuildCourse()
    {
        const float run = 6f, jump = 7f, grav = 20f;
        var rng = new System.Random(courseSeed);
        var stepColor = new Color(0.5f, 0.55f, 0.65f);

        Vector3 top = Vector3.zero; // centre of the current pad's top face
        float half = 5f;
        float heading = 0f;
        platforms.Add(Block("Start", top + Vector3.down * 0.5f, new Vector3(10, 1, 10), new Color(0.35f, 0.4f, 0.5f)).transform);

        for (int i = 0; i <= platformCount; i++)
        {
            bool isGoal = i == platformCount;
            float dy = Mathf.Lerp(-1f, 0.6f, (float)rng.NextDouble());
            if (top.y + dy < 0f) dy = Mathf.Abs(dy) * 0.5f;
            if (top.y + dy > 25f) dy = -Mathf.Abs(dy);
            float reach = run * (jump + Mathf.Sqrt(jump * jump - 2f * grav * dy)) / grav;
            float gap = reach * Mathf.Lerp(0.70f, 0.86f, (float)rng.NextDouble());
            float size = isGoal ? 20f : Mathf.Lerp(1.6f, 2.6f, (float)rng.NextDouble());
            heading = isGoal ? 0f : Mathf.Clamp(heading + Mathf.Lerp(-40f, 40f, (float)rng.NextDouble()), -60f, 60f);
            var dir = Quaternion.Euler(0, heading, 0) * Vector3.forward;

            top += dir * (half + gap + size / 2f) + Vector3.up * dy;
            half = size / 2f;
            var color = isGoal ? new Color(0.3f, 0.7f, 0.4f) : stepColor;
            platforms.Add(Block(isGoal ? "Goal" : "Step", top + Vector3.down * 0.5f, new Vector3(size, 1, size), color).transform);
        }
        goal = top;
    }

    void Update()
    {
        if (!flag.revealed && Vector3.Distance(player.transform.position, goal) < revealRadius)
            flag.Reveal();
    }

    void OnGUI()
    {
        float d = Vector3.Distance(player.transform.position, goal);
        GUI.Label(new Rect(12, 10, 600, 24), "Distance: " + d.ToString("F0") + " m    [WASD] move  [Space] jump  [Esc] cursor");
    }

    public static Material Mat(Color c)
    {
        var shader = Shader.Find("Legacy Shaders/Diffuse");
        var m = shader != null ? new Material(shader) : null;
        if (m != null) m.color = c;
        return m;
    }

    public static GameObject Block(string name, Vector3 pos, Vector3 size, Color c)
    {
        var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
        go.name = name;
        go.transform.position = pos;
        go.transform.localScale = size;
        var m = Mat(c);
        if (m != null) go.GetComponent<Renderer>().sharedMaterial = m;
        else go.GetComponent<Renderer>().material.color = c;
        return go;
    }
}
