// BepInEx 5 plugin that plays the course legitimately, to prove every jump is possible.
// It replaces the Player's input with a simple autopilot but moves the same
// CharacterController under the same limits (run 6, jump 7, gravity 20).
using BepInEx;
using UnityEngine;

[BepInPlugin("sol.mindthegap.bot", "MindTheGapBot", "1.0.0")]
public class BotPlugin : BaseUnityPlugin
{
    const float Run = 6f, Jump = 7f, Grav = 20f;
    CharacterController cc;
    Game g;
    int cur;      // index of the pad we last stood on
    float vy;
    bool finished;
    Vector3 jumpPos; float apex;

    void Update()
    {
        if (finished || Game.Instance == null) return;
        if (g == null)
        {
            g = Game.Instance;
            g.player.enabled = false;
            cc = g.player.GetComponent<CharacterController>();
            // Fixed 1/60 s simulation step, the same as a normal player gets, run as fast
            // as the machine allows.
            QualitySettings.vSyncCount = 0;
            Time.captureFramerate = 60;
        }

        Vector3 pos = cc.transform.position;
        if (cc.isGrounded)
        {
            // Which pad are we on?
            for (int i = cur; i < g.platforms.Count && i <= cur + 1; i++)
                if (Inside(g.platforms[i], pos, 0.45f)) cur = i;
        }
        if (cur == g.platforms.Count - 1 && g.flag.revealed) { Done("COMPLETED all " + cur + " jumps, flag revealed"); return; }
        if (pos.y < g.platforms[cur].position.y - 15f) { Done("FELL after pad " + cur + " pos=" + pos.ToString("F2") + " from=" + g.platforms[cur].position.ToString("F2") + "/" + g.platforms[cur].localScale.x.ToString("F2") + " to=" + g.platforms[cur+1].position.ToString("F2") + "/" + g.platforms[cur+1].localScale.x.ToString("F2") + " jumpedAt=" + jumpPos.ToString("F2") + " apex=" + apex.ToString("F2") + " dt=" + Time.deltaTime); return; }

        Transform target = g.platforms[Mathf.Min(cur + 1, g.platforms.Count - 1)];
        if (cur == g.platforms.Count - 1) target = g.platforms[cur];
        Vector3 to = target.position - pos; to.y = 0f;
        Vector3 dir = to.magnitude > 0.1f ? to.normalized : Vector3.zero;

        if (cc.isGrounded)
        {
            vy = -1f;
            // Jump once the next step forward would leave the current pad.
            bool onCur = Inside(g.platforms[cur], pos, 0f);
            bool leaving = !Inside(g.platforms[cur], pos + dir * 0.12f, 0f);
            if (cur < g.platforms.Count - 1 && onCur && leaving) { vy = Jump; jumpPos = pos; apex = pos.y; }
        }
        apex = Mathf.Max(apex, pos.y);
        vy -= Grav * Time.deltaTime;
        cc.Move((dir * Run + Vector3.up * vy) * Time.deltaTime);
    }

    static bool Inside(Transform pad, Vector3 p, float margin)
    {
        float h = pad.localScale.x / 2f + margin;
        return Mathf.Abs(p.x - pad.position.x) <= h && Mathf.Abs(p.z - pad.position.z) <= h;
    }

    void Done(string msg)
    {
        finished = true;
        Logger.LogInfo("BOT " + msg + " t=" + Time.timeSinceLevelLoad.ToString("F0") + "s");
        System.IO.File.WriteAllText("bot_result.txt", msg + "\n");
        Application.Quit();
    }
}
