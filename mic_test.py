import math
import pyaudio
import speech_recognition as sr

FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
CHUNK = 1024
SECONDS = 4

p = pyaudio.PyAudio()
stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True, frames_per_buffer=CHUNK)
print("Recording 4 seconds... speak into the mic NOW")
frames = []
for _ in range(int(RATE / CHUNK * SECONDS)):
    data = stream.read(CHUNK)
    frames.append(data)
stream.stop_stream()
stream.close()
p.terminate()

rms = math.sqrt(sum(int.from_bytes(b, "little", signed=True) ** 2 for b in b"".join(frames)) / len(b"".join(frames)) / 2)
print("Max audio level (RMS):", rms)
if rms < 200:
    print("=> VERY LOW / SILENCE: mic muted or no permission, or nobody spoke.")
elif rms < 1000:
    print("=> LOW: some sound but quiet.")
else:
    print("=> GOOD: mic captures sound!")

audio = sr.AudioData(b"".join(frames), RATE, 2)
try:
    text = sr.Recognizer().recognize_google(audio)
    print("Google heard:", text)
except sr.RequestError as e:
    print("Google ERROR (internet/API):", e)
except sr.UnknownValueError:
    print("Google could not understand (still internet OK).")
