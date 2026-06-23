# Model Assets

Large model weights are intentionally not shipped in the public repository.

If you want real local pest recognition instead of mock inference:

1. place your model weights in this directory
2. point `YOLO_MODEL_PATH` in `backend/.env` to the file you want to use
3. set `USE_MOCK_INFERENCE=false`

The default public setup keeps mock inference enabled so the project can start without private or bulky assets.
