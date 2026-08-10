import sounddevice as sd


def list_devices():
    """Print all available audio input/output devices."""
    devices = sd.query_devices()

    print("\nAvailable Audio Devices:\n")

    for i, device in enumerate(devices):
        print(f"[{i}] {device['name']}")
        print(f"    Input Channels : {device['max_input_channels']}")
        print(f"    Output Channels: {device['max_output_channels']}")
        print()