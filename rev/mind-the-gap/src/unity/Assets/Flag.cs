using System.IO;
using UnityEngine;

// The flag is a few hundred bars that do not exist until Reveal() runs.
//
// Each bar is stored as two endpoints, and each endpoint is expressed in the local
// space of one link in a chain of nested, rotated, unevenly scaled transforms. The
// only thing that turns those numbers back into world positions is Unity's own
// transform hierarchy, so the data is meaningless outside a running game.
public class Flag : MonoBehaviour
{
    public const float Pixel = 0.06f;
    public const int FrameCount = 12;
    public const int FrameSeed = 0x5EED;
    public bool revealed;

    // Also called by Builder.cs at build time to encode the endpoints.
    public static Transform[] BuildFrames(Transform root)
    {
        var rng = new System.Random(FrameSeed);
        var frames = new Transform[FrameCount];
        Transform parent = root;
        for (int i = 0; i < FrameCount; i++)
        {
            var t = new GameObject("f" + i).transform;
            t.SetParent(parent, false);
            t.localPosition = Rand(rng, -4f, 4f);
            t.localRotation = Quaternion.Euler(Rand(rng, -180f, 180f));
            t.localScale = Rand(rng, 0.7f, 1.4f);
            frames[i] = parent = t;
        }
        return frames;
    }

    public void Reveal()
    {
        if (revealed) return;
        revealed = true;

        var frames = BuildFrames(transform);
        var mat = Game.Mat(new Color(1f, 0.85f, 0.1f));
        var r = new BinaryReader(new MemoryStream(Resources.Load<TextAsset>("flag").bytes));
        int n = r.ReadInt32();
        for (int i = 0; i < n; i++)
        {
            Vector3 a = ReadPoint(r, frames), b = ReadPoint(r, frames);
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Destroy(go.GetComponent<Collider>());
            if (mat != null) go.GetComponent<Renderer>().sharedMaterial = mat;
            go.transform.position = (a + b) / 2f;
            go.transform.localScale = new Vector3(Vector3.Distance(a, b), Pixel, Pixel);
            go.transform.SetParent(transform, true);
        }
    }

    static Vector3 ReadPoint(BinaryReader r, Transform[] frames)
    {
        int frame = r.ReadByte();
        var local = new Vector3(r.ReadSingle(), r.ReadSingle(), r.ReadSingle());
        return frames[frame].TransformPoint(local);
    }

    static Vector3 Rand(System.Random rng, float lo, float hi)
    {
        return new Vector3(
            Mathf.Lerp(lo, hi, (float)rng.NextDouble()),
            Mathf.Lerp(lo, hi, (float)rng.NextDouble()),
            Mathf.Lerp(lo, hi, (float)rng.NextDouble()));
    }
}
