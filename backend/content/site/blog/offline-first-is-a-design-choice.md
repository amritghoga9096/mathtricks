---
slug: offline-first-is-a-design-choice
title: Offline-first is a design choice, not a feature
excerpt: If your app only works when the network does, every dropped connection is a lost lesson. Here is what designing backwards looks like.
description: Why MathTricks judges answers on the device, queues them, and syncs later — and why that changes the whole architecture.
status: published
---
Plenty of apps have an "offline mode". Usually it means a cached screen and a sad banner.

We built the opposite: the app assumes the network is *not* there, and treats a connection as a bonus.

## The question that flips the design

Normal flow:

1. User submits an answer.
2. Server judges it.
3. Server returns the result.

Offline-first flow:

1. User submits an answer.
2. **Device judges it**, immediately.
3. Result is queued.
4. When a connection appears, the queue drains — in order, exactly once.

Everything else follows from that one change.

## What it costs

- Question payloads must carry the answer schema, which means the content pipeline has to validate it.
- The client needs a durable local queue, and a rule for what happens when the server disagrees.
- Sync needs idempotency: the same event arriving twice must not count twice.

That is real engineering. It is also the difference between an app a learner can trust on a patchy connection and one they abandon after the third spinner.

## What it buys

- **No waiting.** Feedback is instant because nothing left the device.
- **No lost work.** Closing the app mid-session does not erase the answers.
- **Honest data.** The server receives what actually happened, in order, with timestamps.

Offline-first is not a checkbox on a feature list. It is an ordering decision made on day one, and it gets more expensive every week you postpone it.
