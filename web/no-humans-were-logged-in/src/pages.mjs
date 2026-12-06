// Generated from the original Flask templates; responses stay byte-identical.

const STYLE = `
<style>
body { margin: 0; font-family: Arial, sans-serif; background: #f4f6f7; color: #172126; }
main { max-width: 1020px; margin: 0 auto; padding: 34px 18px; }
header { border-bottom: 3px solid #295f6f; margin-bottom: 24px; padding-bottom: 16px; }
h1 { margin: 0 0 8px; font-size: 32px; }
a { color: #155d73; }
.panel { background: #fff; border: 1px solid #d5dedf; border-radius: 6px; padding: 18px; margin: 16px 0; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }
label { display: block; font-weight: 700; margin-top: 12px; }
input { width: 100%; box-sizing: border-box; padding: 10px; border: 1px solid #a8b7ba; border-radius: 4px; }
button { margin-top: 14px; border: 0; border-radius: 4px; padding: 10px 14px; background: #295f6f; color: white; font-weight: 700; cursor: pointer; }
code { background: #edf3f4; padding: 2px 4px; border-radius: 3px; }
pre { white-space: pre-wrap; background: #edf3f4; padding: 12px; border-radius: 4px; overflow: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { border-bottom: 1px solid #dde6e8; padding: 8px; text-align: left; vertical-align: top; }
.muted { color: #607178; }
.tag { display: inline-block; border: 1px solid #c7d5d8; border-radius: 999px; padding: 3px 8px; margin-right: 6px; background: #f7fbfb; }
.warning { border-left: 5px solid #bb7a15; }
</style>
`;

export const INDEX_HTML = `
        <!doctype html><title>ContinuityDesk</title>${STYLE}
        <main>
          <header>
            <h1>ContinuityDesk</h1>
            <p>Tenant incident support for operational teams.</p>
          </header>
          <section class="panel">
            <h2>Analyst Login</h2>
            <form method="post" action="/login">
              <label>Email</label>
              <input name="email" value="analyst@harbor.local">
              <label>Password</label>
              <input name="password" value="harbor-view" type="password">
              <button type="submit">Sign in</button>
            </form>
          </section>
          <section class="panel">
            <p class="muted">Public company microsite: <a href="/company">/company</a></p>
          </section>
        </main>
        `;

export const COMPANY_HTML = `
        <!doctype html><title>Merlion Capital</title>${STYLE}
        <main>
          <header>
            <h1>Merlion Capital Trust Team</h1>
            <p>Public assurance profile mirror for customers and support partners.</p>
          </header>
          <section class="panel">
            <h2>Staff Directory</h2>
            <table>
              <tr><th>Name</th><th>Public role</th><th>Profile note</th></tr>
              <tr><td>Iris Tan</td><td>Head of Trust and Safety</td><td>Approves privileged incident reviews.</td></tr>
              <tr><td>Ian Teo</td><td>Risk Analytics</td><td>Maintains weekly exception reports.</td></tr>
              <tr><td>Irene Toh</td><td>Customer Assurance</td><td>Publishes audit letters.</td></tr>
              <tr><td>Dev Patel</td><td>Security Operations</td><td>Coordinates support captures.</td></tr>
            </table>
          </section>
          <section class="panel">
            <h2>Partner handle convention</h2>
            <p>For cross-company support, Merlion short handles use <strong>first initial + family name</strong>, lowercase, with punctuation and spaces stripped.</p>
            <p class="muted">Example: Dev Patel becomes <code>dpatel</code>.</p>
            <p class="muted">Public demo marker: <code>MERLION-PROFILE-DEMO-ONLY</code>. Demo markers never unlock incident records.</p>
          </section>
        </main>
        `;

/** The email is HTML-escaped by the caller, as Jinja did. */
export const dashboardHtml = (email) => `
        <!doctype html><title>Dashboard</title>${STYLE}
        <main>
          <header>
            <h1>ContinuityDesk</h1>
            <p>Signed in as ${email}. <a href="/logout">Log out</a></p>
          </header>
          <section class="panel warning">
            <h2>Analyst Workspace</h2>
            <p>Incident note: tenant audit view says no Merlion admin logged in. Support capture counters were still incremented.</p>
            <p><span class="tag">API</span> Recent audit: <code>/api/audit/recent</code></p>
            <p><span class="tag">API</span> My tickets: <code>/api/tickets</code></p>
            <p><span class="tag">Public</span> Assurance mirror: <a href="/company">/company</a></p>
          </section>
          <section class="panel">
            <h2>Export behavior</h2>
            <p class="muted">The browser only renders the tenant view. The export API returns metadata about other available views.</p>
          </section>
        </main>
        `;
