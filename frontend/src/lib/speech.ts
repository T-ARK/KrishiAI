import { SUPPORTED_LANGUAGE_OPTIONS, type LanguageCode } from './i18n'

export function getSpeechLocale(lang: LanguageCode): string {
  return SUPPORTED_LANGUAGE_OPTIONS.find((l) => l.code === lang)?.speechLocale ?? 'en-IN'
}

export function isSpeechRecognitionSupported(): boolean {
  if (typeof window === 'undefined') return false
  return Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition)
}

export function isSpeechSynthesisSupported(): boolean {
  if (typeof window === 'undefined') return false
  return 'speechSynthesis' in window
}

export interface VoiceListenerHandle {
  stop: () => void
}

export function startVoiceRecognition(
  lang: LanguageCode,
  onTranscript: (text: string, isFinal: boolean) => void,
  onError: (message: string) => void,
  onEnd: () => void,
): VoiceListenerHandle | null {
  const SpeechRecognitionCtor =
    (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition

  if (!SpeechRecognitionCtor) {
    onError('Voice input is not supported in this browser. Try Chrome or Edge, or type your question.')
    return null
  }

  try {
    const recognition = new SpeechRecognitionCtor()
    recognition.lang = getSpeechLocale(lang)
    recognition.interimResults = true
    recognition.maxAlternatives = 1
    recognition.continuous = false

    recognition.onresult = (event: any) => {
      let combined = ''
      let isFinal = false
      for (let i = 0; i < event.results.length; i++) {
        combined += event.results[i][0].transcript
        if (event.results[i].isFinal) isFinal = true
      }
      onTranscript(combined.trim(), isFinal)
    }

    recognition.onerror = (event: any) => {
      const code = event?.error
      if (code === 'not-allowed' || code === 'service-not-allowed') {
        onError('Microphone permission denied. Please enable microphone access in your browser settings.')
      } else if (code === 'no-speech') {
        onError('No speech detected. Please speak clearly near the microphone.')
      } else if (code === 'network') {
        onError('Speech recognition network error. Check connectivity or type your question.')
      } else {
        onError(`Voice recognition unavailable (${code || 'unknown error'}).`)
      }
      onEnd()
    }

    recognition.onend = () => {
      onEnd()
    }

    recognition.start()
    return {
      stop: () => {
        try {
          recognition.stop()
        } catch {
          // ignore already stopped
        }
      },
    }
  } catch {
    onError('Unable to initialize microphone recognition.')
    return null
  }
}

export function speakText(
  text: string,
  lang: LanguageCode,
  onStart?: () => void,
  onEnd?: () => void,
): boolean {
  if (!isSpeechSynthesisSupported() || !text.trim()) {
    onEnd?.()
    return false
  }
  try {
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(text)
    const targetLocale = getSpeechLocale(lang)
    utterance.lang = targetLocale
    utterance.rate = 0.96

    const voices = window.speechSynthesis.getVoices()
    const match =
      voices.find((v) => v.lang.toLowerCase() === targetLocale.toLowerCase()) ||
      voices.find((v) => v.lang.toLowerCase().startsWith(lang.toLowerCase()))
    if (match) utterance.voice = match

    utterance.onstart = () => onStart?.()
    utterance.onend = () => onEnd?.()
    utterance.onerror = () => onEnd?.()

    window.speechSynthesis.speak(utterance)
    return true
  } catch {
    onEnd?.()
    return false
  }
}

export function stopSpeaking() {
  if (isSpeechSynthesisSupported()) {
    window.speechSynthesis.cancel()
  }
}
