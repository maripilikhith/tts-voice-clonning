import {useEffect,useRef,useState} from 'react'
import {Mic,Pause,Play,Square} from 'lucide-react'
import {formatTime} from './api'

export default function Recorder({onRecording,onError}:{onRecording:(file:File)=>void;onError:(message:string)=>void}){
  const [state,setState]=useState<'idle'|'recording'|'paused'>('idle'),[seconds,setSeconds]=useState(0)
  const recorder=useRef<MediaRecorder|null>(null),stream=useRef<MediaStream|null>(null),context=useRef<AudioContext|null>(null),canvas=useRef<HTMLCanvasElement>(null),animation=useRef(0),elapsed=useRef(0),started=useRef(0),mounted=useRef(true),timer=useRef<ReturnType<typeof setInterval>|null>(null)
  function clean(){stream.current?.getTracks().forEach(t=>t.stop());stream.current=null;context.current?.close().catch(()=>{});context.current=null;cancelAnimationFrame(animation.current);if(timer.current)clearInterval(timer.current)}
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;if(recorder.current?.state!=='inactive')recorder.current?.stop();clean()}},[])
  async function start(){
    try{
      if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw new Error('Recording needs a current Chrome or Edge browser on localhost. You can also upload a recording.')
      stream.current=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}})
      if(!mounted.current){clean();return}
      const type=['audio/webm;codecs=opus','audio/ogg;codecs=opus','audio/mp4'].find(t=>MediaRecorder.isTypeSupported(t))
      const instance=new MediaRecorder(stream.current,type?{mimeType:type}:{})
      recorder.current=instance
      const chunks:Blob[]=[]
      instance.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
      instance.onerror=()=>{onError('The microphone stopped unexpectedly. Check your device and try again.');clean();setState('idle')}
      instance.onstop=()=>{
        clean();if(!mounted.current)return;setState('idle')
        const mime=instance.mimeType||'audio/webm',extension=mime.includes('ogg')?'ogg':mime.includes('mp4')?'m4a':'webm'
        if(chunks.length)onRecording(new File(chunks,`Microphone ${new Date().toLocaleTimeString().replace(/:/g,'-')}.${extension}`,{type:mime}))
      }
      elapsed.current=0;started.current=performance.now();setSeconds(0);setState('recording');instance.start(250)
      timer.current=setInterval(()=>{const value=elapsed.current+(instance.state==='recording'?(performance.now()-started.current)/1000:0);setSeconds(value);if(value>=600&&instance.state!=='inactive')instance.stop()},100)
      const audioContext=new AudioContext();context.current=audioContext
      const analyser=audioContext.createAnalyser();analyser.fftSize=1024
      audioContext.createMediaStreamSource(stream.current).connect(analyser)
      const values=new Uint8Array(analyser.frequencyBinCount)
      function draw(){
        const view=canvas.current,ctx=view?.getContext('2d')
        if(view&&ctx){analyser.getByteTimeDomainData(values);ctx.clearRect(0,0,view.width,view.height);ctx.lineWidth=2;ctx.strokeStyle='#8d6ddd';ctx.beginPath();values.forEach((v,i)=>{const x=i*view.width/values.length,y=v/255*view.height;i?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.stroke()}
        animation.current=requestAnimationFrame(draw)
      }draw()
    }catch(error){clean();onError(error instanceof Error?error.message:'Microphone access failed.');setState('idle')}
  }
  function pause(){const instance=recorder.current;if(!instance)return;if(instance.state==='recording'){elapsed.current+=(performance.now()-started.current)/1000;instance.pause();setState('paused')}else{started.current=performance.now();instance.resume();setState('recording')}}
  return <div className={`recorder ${state!=='idle'?'is-recording':''}`}>{state==='idle'?<><div className="mic-orbit"><Mic size={25}/></div><h3>A voice that’s unmistakably you</h3><p>Record 6–15 seconds in a quiet room.<br/>Speak naturally, like you’re telling a story.</p><button className="button record-button" onClick={start}><Mic size={16}/>Record my voice</button></>:<><div className="recording-top"><span className={`recording-dot ${state==='paused'?'paused':''}`}/>{state==='paused'?'Paused':'Recording'}<strong>{formatTime(seconds)}</strong></div><canvas ref={canvas} width="500" height="80" aria-label="Live microphone waveform"/><div className="record-actions"><button className="button secondary" onClick={pause}>{state==='paused'?<Play size={15}/>:<Pause size={15}/>} {state==='paused'?'Resume':'Pause'}</button><button className="button primary" onClick={()=>recorder.current?.stop()}><Square size={13} fill="currentColor"/>Stop & preview</button></div><p>Your microphone stays on this device.</p></>}</div>
}
