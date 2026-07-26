# fl

Federated learning. Shared MLP definition (3 -> 8 ReLU -> 1 Sigmoid) plus
`train_local(...)` (client, trains on `S_real`) and `fedavg(...)` (coordinator,
aggregates the weight deltas). The model architecture must be identical on both
sides for the weights to line up. Built in phase 5.
