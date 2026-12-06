# Quickstart

This gets one node enrolled and attested against your controller. You need the controller's URL, which your Tessera admin can give you.

## 1. Install the CLI

```sh
curl -fsSL https://get.tessera.example/install.sh | sh
tess --version
```

Prefer clicking? Everything below also works from the controller console in your browser.

## 2. Point it at your controller

```sh
tess login https://controller.your-company.example
```

## 3. Enrol the node

Pick a name that is unique in your fleet, then choose an enrolment secret. The secret stays on this machine and with the controller; it is never sent again after enrolment.

```sh
tess enrol build-runner-01
Enrolment secret: ••••••••••••
✓ build-runner-01 enrolled
```

In the console, the same thing is **Enrol a device**.

## 4. Attest

```sh
tess attest build-runner-01
✓ attested · session valid for 1h
```

In the console, use **Attest a node** and then **Start handshake**. Once attested, the dashboard shows the node and its last handshake.

::: tip
Only the `controller` identity can open the deployment manifest. Regular nodes see the fleet overview.
:::

Next, read [Concepts](/concepts) to see how nodes, the controller and the fleet fit together.
