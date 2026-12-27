# VetDesk · A veterinary front desk in LangGraph

Ask about a dog checkup, switch to a cat, then request a person. Watch the chat update the price, keep the service and open a single simulated staff ticket. All clinic details are fictional. Use synthetic messages only.

## Run locally

```sh
docker build -t vetdesk .
docker run --rm -p 127.0.0.1:8765:8000 vetdesk
```

Open the [chat](http://127.0.0.1:8765) or [interactive API](http://127.0.0.1:8765/docs). No API keys required.

| Try in order | What to look for |
| --- | --- |
| Dog checkup | The catalog returns $45. |
| And for a cat? | The service stays the same and the quote changes to $35. |
| Talk to staff → Opening hours | Both replies show the same ticket. Select **New chat** to resume automated answers. |

## How it works

FastAPI accepts `POST /chat` with `{"message":"Dog checkup"}`. Pass the returned `session_id` on later turns. Inspect `GET /sessions/{session_id}` to verify the pet, service and ticket. LangGraph routes each turn to a tool using local TF-IDF similarity and explicit rules. Tools supply the facts. No external LLM, messaging service or staff queue is connected.

This English demo uses a single process and a lock for consistent updates. Memory holds up to 512 sessions for 30 minutes after the latest message. Restarting clears all sessions. Unfamiliar phrasing can be misclassified. Keep the demo local and use a veterinarian for medical concerns.

## Evaluation and delivery

Run `docker build --target tests -t vetdesk:tests .` followed by `docker run --rm vetdesk:tests`. The [API tests](test_demo.py) check tool selection, quoted prices, session isolation, invalid input and repeated handoffs. The [workflow](.github/workflows/verify.yml) runs tests and builds the runtime on pushes and pull requests. Only a pushed `v*` tag triggers publication to GitHub Container Registry.
