# Concepts

## Nodes

A node is anything that needs an identity: a server, a container, an AI agent, a CI runner. Each node has a name and an enrolment secret that only it and the controller know.

## The controller

The controller is the source of truth for your fleet. It keeps the list of enrolled nodes, runs attestation and hands out sessions. It is also a node itself, called `controller`, and acts as the fleet's **root authority**.

Nobody holds the controller's own enrolment secret. It is generated when the controller first starts and never leaves it.

## Attestation

Attestation is how a node proves it is who it says it is. The node and the controller run a short handshake, and at the end the controller is convinced the node holds its enrolment secret without the secret ever crossing the network.

A successful attestation gives the node a session. Sessions are bound to the node that earned them and expire on their own.

## Fleet

Your fleet is every node enrolled with one controller. The dashboard shows each node, when it last attested and what role its session has.

## Deployment manifest

The deployment manifest is the signed artifact your fleet deploys from. Only a session for the `controller` identity can read it.
