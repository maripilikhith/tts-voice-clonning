import {useEffect,useRef,useState} from 'react'
import WaveSurfer from 'wavesurfer.js'
import Regions from 'wavesurfer.js/dist/plugins/regions.esm.js'
import {Pause,Play,Volume2} from 'lucide-react'
import {formatTime} from './api'

export default function AudioPlayer({url,trim,onTrim}:{url:string;trim?:[number,number];onTrim?:(start:number,end:number)=>void}){
  const container=useRef<HTMLDivElement>(null), wave=useRef<WaveSurfer|null>(null)
  const [ready,setReady]=useState(false),[playing,setPlaying]=useState(false),[duration,setDuration]=useState(0),[position,setPosition]=useState(0),[volume,setVolume]=useState(1),[rate,setRate]=useState(1),[error,setError]=useState('')
  const latest=useRef({trim,onTrim});latest.current={trim,onTrim}
  const regionRef=useRef<ReturnType<Regions['addRegion']>|null>(null)
  useEffect(()=>{
    setReady(false);setPlaying(false);setError('');setPosition(0)
    if(!container.current)return
    const regions=Regions.create()
    const instance=WaveSurfer.create({container:container.current,height:78,waveColor:'#c5b9e7',progressColor:'#7b5ccc',cursorColor:'#7b5ccc',barWidth:3,barGap:3,barRadius:3,normalize:true,plugins:latest.current.trim?[regions]:[]})
    wave.current=instance
    instance.on('ready',()=>{
      setReady(true);setDuration(instance.getDuration())
      if(latest.current.trim){
        regionRef.current=regions.addRegion({start:latest.current.trim[0],end:latest.current.trim[1],color:'rgba(123,92,204,.12)',drag:true,resize:true,minLength:1,maxLength:30})
      }
    })
    regions.on('region-updated',r=>latest.current.onTrim?.(r.start,r.end))
    instance.on('timeupdate',setPosition)
    instance.on('play',()=>setPlaying(true));instance.on('pause',()=>setPlaying(false));instance.on('finish',()=>setPlaying(false))
    instance.on('error',e=>{if(e.name!=='AbortError')setError('Could not load this audio. Try refreshing or check the local server.')})
    instance.load(url).catch(e=>{if(e.name!=='AbortError')setError('Audio could not be loaded.')})
    return()=>{instance.destroy();wave.current=null;regionRef.current=null}
  },[url])
  useEffect(()=>{if(regionRef.current&&trim)regionRef.current.setOptions({start:trim[0],end:trim[1]})},[trim?.[0],trim?.[1]])
  useEffect(()=>{wave.current?.setVolume(volume)},[volume,ready])
  useEffect(()=>{wave.current?.setPlaybackRate(rate,true)},[rate,ready])
  function toggle(){if(!wave.current)return;if(trim&&!playing){wave.current.play(trim[0],trim[1]).catch(()=>setError('Playback could not start.'))}else{wave.current.playPause().catch(()=>setError('Playback could not start.'))}}
  return <div className="audio-player"><div className="waveform" ref={container} aria-label="Interactive audio waveform"/>{error&&<p className="error-inline" role="alert">{error}</p>}<div className="player-controls"><button className="play-button" onClick={toggle} disabled={!ready} aria-label={playing?'Pause audio':'Play audio'}>{playing?<Pause size={17}/>:<Play size={17} fill="currentColor"/>}</button><span className="timecode">{formatTime(position)} <span>/ {formatTime(duration)}</span></span><div className="player-spacer"/><Volume2 size={15}/><input aria-label="Playback volume" type="range" min="0" max="1" step=".05" value={volume} onChange={e=>setVolume(+e.target.value)} className="volume"/><select aria-label="Playback speed" value={rate} onChange={e=>setRate(+e.target.value)} className="rate-select">{[.75,1,1.25,1.5,2].map(v=><option key={v} value={v}>{v}×</option>)}</select></div></div>
}
