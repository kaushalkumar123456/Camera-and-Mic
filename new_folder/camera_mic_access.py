import cv2
import sounddevice as sd
import numpy as np

# --- CAMERA ACCESS ---
def open_camera():
    cap = cv2.VideoCapture(0)  # 0 = default webcam
    if not cap.isOpened():
        print("Error: Could not access the camera.")
        return

    print("Press 'q' to quit the camera window.")
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to capture frame.")
            break

        cv2.imshow("Camera Feed", frame)

        # Exit when user presses 'q'
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()


# --- MICROPHONE ACCESS ---
def record_audio(duration=5, sample_rate=44100):
    print(f"Recording audio for {duration} seconds...")
    audio = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=2, dtype='float64')
    sd.wait()  # Wait until recording is finished
    print("Recording complete.")
    return audio


if __name__ == "__main__":
    open_camera()

    # Record 5 seconds of audio
    audio_data = record_audio()
    print("Audio shape:", audio_data.shape)
