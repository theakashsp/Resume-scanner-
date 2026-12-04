import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Clock,
  Flag,
  Mic,
  MicOff,
  Pause,
  Play,
  RefreshCw,
  Send,
  Volume2,
  VolumeX,
  Wifi,
  WifiOff,
} from 'lucide-react';
import interviewApi from './interviewApi';

function formatCountdown(seconds) {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return window.btoa(binary);
}

function base64ToInt16(b64) {
  const binary = window.atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return new Int16Array(bytes.buffer);
}

export default function VoiceInterview({
  session,
  currentQuestion,
  historyItems = [],
  onAnswerEvaluated,
  onNextQuestionLoaded,
  onSessionCompleted,
}) {
  const [wsStatus, setWsStatus] = useState('connecting'); // connecting | connected | disconnected | error
  const [liveProvider, setLiveProvider] = useState('adaptive_voice_bridge');
  const [isPaused, setIsPaused] = useState(false);
  const [isMutedVoice, setIsMutedVoice] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [micError, setMicError] = useState('');
  const [transcriptInput, setTranscriptInput] = useState('');
  const [liveAiCaptions, setLiveAiCaptions] = useState('');
  const [latestEvaluation, setLatestEvaluation] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [error, setError] = useState('');
  const [remainingSec, setRemainingSec] = useState(() => {
    const exp = Number(session?.expires_at || 0);
    if (!exp) return (session?.duration || 30) * 60;
    return Math.max(0, Math.floor(exp - Date.now() / 1000));
  });

  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const processorRef = useRef(null);
  const rafRef = useRef(null);
  const recognitionRef = useRef(null);
  const playNextTimeRef = useRef(0);
  const questionStartRef = useRef(Date.now());
  const isPausedRef = useRef(false);
  const isMutedRef = useRef(false);
  const liveProviderRef = useRef('adaptive_voice_bridge');
  const currentQuestionRef = useRef(currentQuestion);

  useEffect(() => {
    isPausedRef.current = isPaused;
  }, [isPaused]);

  useEffect(() => {
    isMutedRef.current = isMutedVoice;
    if (isMutedVoice && typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
  }, [isMutedVoice]);

  useEffect(() => {
    liveProviderRef.current = liveProvider;
  }, [liveProvider]);

  useEffect(() => {
    currentQuestionRef.current = currentQuestion;
    questionStartRef.current = Date.now();
  }, [currentQuestion]);

  const speakText = useCallback((text) => {
    if (!text || isMutedRef.current) return;
    if (typeof window === 'undefined' || !window.speechSynthesis) return;
    try {
      window.speechSynthesis.cancel();
      const utter = new window.SpeechSynthesisUtterance(text);
      utter.rate = 1.02;
      utter.pitch = 1.0;
      window.speechSynthesis.speak(utter);
    } catch {
      // Ignore browser speech synthesis failures
    }
  }, []);

  const playPcmChunk = useCallback((b64) => {
    if (isMutedRef.current) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!audioCtxRef.current || audioCtxRef.current.state === 'closed') {
        audioCtxRef.current = new AudioCtx({ sampleRate: 24000 });
      }
      const ctx = audioCtxRef.current;
      const pcm = base64ToInt16(b64);
      const floatBuf = new Float32Array(pcm.length);
      for (let i = 0; i < pcm.length; i += 1) {
        floatBuf[i] = pcm[i] / 32768;
      }
      const audioBuf = ctx.createBuffer(1, floatBuf.length, 24000);
      audioBuf.getChannelData(0).set(floatBuf);
      const source = ctx.createBufferSource();
      source.buffer = audioBuf;
      source.connect(ctx.destination);
      const startAt = Math.max(ctx.currentTime, playNextTimeRef.current);
      source.start(startAt);
      playNextTimeRef.current = startAt + audioBuf.duration;
    } catch {
      // Non-fatal audio playback skip
    }
  }, []);

  const stopMicrophone = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (processorRef.current) {
      try {
        processorRef.current.disconnect();
      } catch {}
      processorRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
      } catch {}
      recognitionRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
    }
    setMicActive(false);
    setMicLevel(0);
  }, []);

  const startMicrophone = useCallback(async () => {
    setMicError('');
    if (!navigator?.mediaDevices?.getUserMedia) {
      setMicError('Microphone API unavailable in this browser. Type or paste your answer below.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      setMicActive(true);

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        const ctx = new AudioCtx({ sampleRate: 16000 });
        audioCtxRef.current = ctx;
        const source = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);

        const dataArray = new Uint8Array(analyser.frequencyBinCount);
        const sampleLevel = () => {
          if (!mediaStreamRef.current) return;
          analyser.getByteFrequencyData(dataArray);
          let sum = 0;
          for (let i = 0; i < dataArray.length; i += 1) sum += dataArray[i];
          const avg = sum / dataArray.length;
          setMicLevel(Math.min(100, Math.round((avg / 128) * 100)));
          rafRef.current = requestAnimationFrame(sampleLevel);
        };
        rafRef.current = requestAnimationFrame(sampleLevel);

        if (typeof ctx.createScriptProcessor === 'function') {
          const proc = ctx.createScriptProcessor(4096, 1, 1);
          proc.onaudioprocess = (ev) => {
            if (isPausedRef.current) return;
            if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
            if (liveProviderRef.current !== 'gemini_live') return;
            const input = ev.inputBuffer.getChannelData(0);
            const pcm16 = new Int16Array(input.length);
            for (let i = 0; i < input.length; i += 1) {
              const s = Math.max(-1, Math.min(1, input[i]));
              pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
            }
            wsRef.current.send(
              JSON.stringify({
                type: 'audio_chunk',
                data_b64: arrayBufferToBase64(pcm16.buffer),
              })
            );
          };
          source.connect(proc);
          proc.connect(ctx.destination);
          processorRef.current = proc;
        }
      }

      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SpeechRec) {
        const rec = new SpeechRec();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = 'en-US';
        rec.onresult = (event) => {
          if (isPausedRef.current) return;
          let fullFinal = '';
          let interim = '';
          for (let i = 0; i < event.results.length; i += 1) {
            const text = event.results[i][0]?.transcript || '';
            if (event.results[i].isFinal) {
              fullFinal += `${text} `;
            } else {
              interim += `${text} `;
            }
          }
          const combined = `${fullFinal}${interim}`.trim();
          if (combined) setTranscriptInput(combined);
        };
        rec.onerror = () => {
          // Non-fatal: user can still speak/type
        };
        rec.onend = () => {
          if (mediaStreamRef.current && !isPausedRef.current) {
            try {
              rec.start();
            } catch {}
          }
        };
        recognitionRef.current = rec;
        rec.start();
      }
    } catch (err) {
      setMicError(
        err?.name === 'NotAllowedError'
          ? 'Microphone permission denied. Allow mic access or type your answer below.'
          : 'Could not initialize microphone audio stream.'
      );
      setMicActive(false);
    }
  }, []);

  const connectWebSocket = useCallback(() => {
    if (!session?.session_id) return;
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) return;

    setWsStatus('connecting');
    setError('');
    const wsUrl = interviewApi.getVoiceWebSocketUrl(session.session_id);
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsStatus('connected');
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === 'session_ready') {
          const prov = msg.live_provider || 'adaptive_voice_bridge';
          setLiveProvider(prov);
          if (msg.current_question) {
            onNextQuestionLoaded?.({ session: msg.session, question: msg.current_question });
            if (prov !== 'gemini_live' && msg.speak_text) {
              speakText(msg.speak_text);
            }
          }
        } else if (msg.type === 'fallback_activated') {
          setLiveProvider('adaptive_voice_bridge');
          if (currentQuestionRef.current?.question_text) {
            speakText(currentQuestionRef.current.question_text);
          }
        } else if (msg.type === 'audio_chunk' && msg.data_b64) {
          playPcmChunk(msg.data_b64);
        } else if (msg.type === 'ai_transcript_delta' && msg.text) {
          setLiveAiCaptions((prev) => `${prev} ${msg.text}`.trim());
        } else if (msg.type === 'user_transcript_delta' && msg.text) {
          setTranscriptInput((prev) => `${prev} ${msg.text}`.trim());
        } else if (msg.type === 'interviewer_turn') {
          setSubmitting(false);
          setLatestEvaluation(msg.evaluation || null);
          onAnswerEvaluated?.({ session: msg.session, evaluation: msg.evaluation });
          if (msg.next_question) {
            onNextQuestionLoaded?.({ session: msg.session, question: msg.next_question });
            setTranscriptInput('');
          }
          if (msg.speak_text && liveProviderRef.current !== 'gemini_live') {
            speakText(msg.speak_text);
          }
        } else if (msg.type === 'question_prompt' && msg.question) {
          onNextQuestionLoaded?.({ session: msg.session, question: msg.question });
          setTranscriptInput('');
          if (msg.speak_text && liveProviderRef.current !== 'gemini_live') {
            speakText(msg.speak_text);
          }
        } else if (msg.type === 'interview_completed' && msg.report) {
          setCompleting(false);
          stopMicrophone();
          onSessionCompleted?.(msg.report);
        } else if (msg.type === 'error') {
          setSubmitting(false);
          setError(msg.detail || 'Voice interview error occurred.');
        }
      } catch {
        // Ignore malformed packets
      }
    };

    ws.onerror = () => {
      setWsStatus('error');
    };

    ws.onclose = () => {
      setWsStatus('disconnected');
    };
  }, [
    onAnswerEvaluated,
    onNextQuestionLoaded,
    onSessionCompleted,
    playPcmChunk,
    session?.session_id,
    speakText,
    stopMicrophone,
  ]);

  useEffect(() => {
    connectWebSocket();
    const timer = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'ping' }));
      }
    }, 25000);
    return () => {
      clearInterval(timer);
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      try {
        wsRef.current?.close();
      } catch {}
      stopMicrophone();
      if (typeof window !== 'undefined' && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, [connectWebSocket, stopMicrophone]);

  useEffect(() => {
    if (!session?.expires_at) return undefined;
    const tick = () => {
      const left = Math.max(0, Math.floor(Number(session.expires_at) - Date.now() / 1000));
      setRemainingSec(left);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [session?.expires_at]);

  if (!session || !currentQuestion) {
    return null;
  }

  const maxQ = Number(session.max_questions || 8);
  const qNum = Number(currentQuestion.question_number || 1);
  const progressPct = Math.min(100, Math.round((qNum / maxQ) * 100));

  const togglePause = () => {
    const next = !isPaused;
    setIsPaused(next);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: next ? 'pause' : 'resume' }));
    }
    if (next && typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
  };

  const handleSubmitVoiceTurn = async (e) => {
    e?.preventDefault();
    setError('');
    const text = transcriptInput.trim();
    if (!text) {
      setError('Speak your answer or enter your response transcript before submitting.');
      return;
    }
    const elapsed = Math.max(1, Math.round((Date.now() - questionStartRef.current) / 1000));
    setSubmitting(true);

    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: 'candidate_transcript',
          question_id: currentQuestion.question_id,
          text,
          response_duration_seconds: elapsed,
        })
      );
      return;
    }

    // Fallback HTTP submit if WS disconnected temporarily
    try {
      const res = await interviewApi.submitAnswer(session.session_id, {
        question_id: currentQuestion.question_id,
        answer_text: text,
        response_duration_seconds: elapsed,
      });
      setLatestEvaluation(res.evaluation);
      onAnswerEvaluated?.(res);
      if (res.session_completed) {
        const rep = await interviewApi.completeSession(session.session_id);
        onSessionCompleted?.(rep);
      } else if (res.next_question) {
        onNextQuestionLoaded?.({ session: res.session, question: res.next_question });
        setTranscriptInput('');
        speakText(res.next_question.question_text);
      }
    } catch (err) {
      setError(interviewApi.formatError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleEndVoiceInterview = async () => {
    setCompleting(true);
    stopMicrophone();
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'complete_interview' }));
      return;
    }
    try {
      const rep = await interviewApi.completeSession(session.session_id);
      onSessionCompleted?.(rep);
    } catch (err) {
      setError(interviewApi.formatError(err));
      setCompleting(false);
    }
  };

  return (
    <div className="row g-4">
      <div className="col-lg-8">
        {/* Voice Session Header & Controls */}
        <div className="iv-card mb-3 py-3">
          <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-2">
            <div>
              <strong style={{ color: '#064e3b' }}>{session.target_role}</strong>
              <span className="iv-chip iv-chip--green ms-2">
                {liveProvider === 'gemini_live' ? 'Gemini Live Audio' : 'Adaptive Voice Bridge'}
              </span>
              <span className={`iv-chip ms-2 ${wsStatus === 'connected' ? 'iv-chip--blue' : 'iv-chip--red'}`}>
                {wsStatus === 'connected' ? <Wifi size={12} /> : <WifiOff size={12} />}
                {wsStatus}
              </span>
            </div>
            <div className="d-flex align-items-center gap-2 flex-wrap">
              <span className="small fw-semibold" style={{ color: '#047857' }}>
                Question {qNum} of {maxQ}
              </span>
              <span className={`iv-timer ${remainingSec < 180 ? 'iv-timer--low' : ''}`}>
                <Clock size={15} />
                {formatCountdown(remainingSec)}
              </span>
              {wsStatus !== 'connected' && (
                <button
                  type="button"
                  className="btn btn-outline-success btn-sm d-inline-flex align-items-center gap-1"
                  onClick={connectWebSocket}
                >
                  <RefreshCw size={13} /> Reconnect
                </button>
              )}
              <button
                type="button"
                className="btn btn-outline-danger btn-sm d-inline-flex align-items-center gap-1"
                onClick={handleEndVoiceInterview}
                disabled={completing}
              >
                <Flag size={14} /> {completing ? 'Finishing...' : 'End Interview'}
              </button>
            </div>
          </div>
          <div className="iv-progress-track">
            <div className="iv-progress-fill" style={{ width: `${progressPct}%` }} />
          </div>
        </div>

        {/* Spoken Question Panel */}
        <div className="iv-question-box mb-3">
          <div className="d-flex justify-content-between align-items-center flex-wrap gap-2">
            <div className="d-flex gap-2 align-items-center">
              <span className="iv-chip iv-chip--green">{currentQuestion.topic}</span>
              <span className="iv-chip iv-chip--blue">{currentQuestion.difficulty}</span>
              {currentQuestion.is_followup && (
                <span className="iv-chip iv-chip--amber">Adaptive Follow-Up</span>
              )}
            </div>
            <div className="d-flex gap-2">
              <button
                type="button"
                className="btn btn-sm btn-outline-success"
                onClick={() => speakText(currentQuestion.question_text)}
              >
                Replay Question
              </button>
              <button
                type="button"
                className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1"
                onClick={() => setIsMutedVoice((m) => !m)}
                aria-label={isMutedVoice ? 'Unmute AI voice' : 'Mute AI voice'}
              >
                {isMutedVoice ? <VolumeX size={14} /> : <Volume2 size={14} />}
                {isMutedVoice ? 'AI Muted' : 'AI Audio On'}
              </button>
            </div>
          </div>
          <p className="iv-question-text">{currentQuestion.question_text}</p>
          {liveAiCaptions && (
            <p className="small text-muted mt-2 mb-0">
              <strong>Live AI Voice Captions:</strong> {liveAiCaptions}
            </p>
          )}
        </div>

        {/* Real Microphone Capture & Live Transcript Card */}
        <div className="iv-card">
          <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
            <div className="d-flex gap-2 flex-wrap">
              {!micActive ? (
                <button
                  type="button"
                  className="btn btn-success d-inline-flex align-items-center gap-2"
                  onClick={startMicrophone}
                >
                  <Mic size={16} /> Start Microphone
                </button>
              ) : (
                <button
                  type="button"
                  className="btn btn-outline-danger d-inline-flex align-items-center gap-2"
                  onClick={stopMicrophone}
                >
                  <MicOff size={16} /> Stop Microphone
                </button>
              )}
              <button
                type="button"
                className="btn btn-outline-success d-inline-flex align-items-center gap-1"
                onClick={togglePause}
              >
                {isPaused ? <Play size={15} /> : <Pause size={15} />}
                {isPaused ? 'Resume' : 'Pause'}
              </button>
            </div>

            <div className="d-flex align-items-center gap-2" style={{ minWidth: 180 }}>
              <span className="small text-muted">Mic Level</span>
              <div className="iv-progress-track flex-grow-1" style={{ height: 10 }}>
                <div
                  className="iv-progress-fill"
                  style={{ width: `${micActive && !isPaused ? micLevel : 0}%` }}
                />
              </div>
            </div>
          </div>

          {micError && (
            <div className="alert alert-warning py-2 small mb-3" role="alert">
              {micError}
            </div>
          )}

          <form onSubmit={handleSubmitVoiceTurn}>
            <label htmlFor="voice-transcript-input" className="form-label fw-bold" style={{ color: '#064e3b' }}>
              Live Spoken Answer Transcript (editable before submit)
            </label>
            <textarea
              id="voice-transcript-input"
              className="form-control mb-3"
              rows={5}
              placeholder="Click Start Microphone and speak your technical answer — your words appear here in real time..."
              value={transcriptInput}
              onChange={(e) => setTranscriptInput(e.target.value)}
              disabled={submitting}
            />
            {error && (
              <div className="alert alert-danger py-2 mb-3" role="alert">
                {error}
              </div>
            )}
            <div className="d-flex justify-content-end">
              <button
                type="submit"
                className="btn btn-success px-4 d-inline-flex align-items-center gap-2"
                disabled={submitting}
              >
                <Send size={16} />
                {submitting ? 'Evaluating Spoken Answer...' : 'Submit Spoken Answer & Continue'}
              </button>
            </div>
          </form>

          {latestEvaluation && (
            <div className="mt-4 pt-3 border-top border-success-subtle">
              <div className="d-flex justify-content-between align-items-center mb-2">
                <strong style={{ color: '#064e3b' }}>Last Turn Rubric Score</strong>
                <span className="iv-chip iv-chip--green">{latestEvaluation.overall_score}%</span>
              </div>
              <p className="small mb-0" style={{ color: '#065f46' }}>
                {latestEvaluation.feedback}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Right Column: Voice Transcript Log */}
      <div className="col-lg-4">
        <div className="iv-card iv-card--mint h-100">
          <div className="iv-section-title">Voice Conversation Transcript ({historyItems.length})</div>
          {historyItems.length === 0 ? (
            <p className="small text-muted mb-0">
              Your spoken questions, transcribed answers, and rubric scores appear here as each turn completes.
            </p>
          ) : (
            <div style={{ maxHeight: 460, overflowY: 'auto' }}>
              {historyItems.map((item) => (
                <div key={item.question.question_id} className="iv-history-item">
                  <div className="d-flex justify-content-between align-items-center mb-1">
                    <span className="iv-chip iv-chip--green">{item.question.topic}</span>
                    {item.evaluation && (
                      <strong className="small" style={{ color: '#047857' }}>
                        {item.evaluation.overall_score}%
                      </strong>
                    )}
                  </div>
                  <div className="small fw-semibold mb-1" style={{ color: '#064e3b' }}>
                    Q{item.question.question_number}: {item.question.question_text}
                  </div>
                  {item.evaluation?.feedback && (
                    <div className="small text-muted">{item.evaluation.feedback}</div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
