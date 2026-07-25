# Client (Client Layer)

Software on a student's device. `S_real` and `e_i` stay inside it — only the
ready flag, the ZKP proof, the signature, and the model delta ever leave.

Built two ways from one core:

- **`StudentClient` class** (`service/student_client.py`) — the reusable unit the
  simulator instantiates for each of the N students.
- **FastAPI service** (`app.py`, `controller/routes.py`) — a thin wrapper over the
  class, for a UI or remote use. The simulator uses the class directly; the UI
  talks to the service. No duplicated logic.

Layered `controller -> service -> utils`:

```
service/student_client.py   the device: read_state, make_readiness, sign, train
utils/error_model.py        e_i (weighted MSE) + the ready decision
utils/serialization.py      model weights <-> JSON
utils/__init__.py           puts the shared packages on sys.path
controller/routes.py        thin HTTP routes
app.py / run.py             FastAPI service on :8200
```

The heavy lifting comes from the shared `packages/`: `prove` from `zkp`, `sign`
from `signing`, `train_local` from `fl`, `ReadinessPackage` from `schemas`.

## Run

```bash
cd client && pip install -r requirements.txt && python run.py
```

Interactive API docs at `http://127.0.0.1:8200/docs`.

## Test

`test_student_client.py` tests the class directly. `test_service.py` hits the
live service and skips if it isn't up. ZKP-proof tests skip if the circuit
isn't built.

```bash
pytest
```
