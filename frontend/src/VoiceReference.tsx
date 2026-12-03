import {useEffect,useRef,useState} from 'react'
import {Check,ChevronDown,FileAudio,Plus,Scissors,ShieldCheck,Trash2,UploadCloud} from 'lucide-react'
import {api,formatTime,type Language,type Profile,type Reference} from './api'
import AudioPlayer from './AudioPlayer'
import Recorder from './Recorder'

export default function VoiceReference({language='en',profiles,selected,onSelect,onSaved,onError}:{language?:Language;profiles:Profile[];selected:string;onSelect:(id:string)=>void;onSaved:()=>Promise<void>;onError:(s:string)=>void}){
  const [reference,setReference]=useState<Reference|null>(null),[tab,setTab]=useState<'record'|'upload'>('record'),[busy,setBusy]=useState(false),[drag,setDrag]=useState(false),[trim,setTrim]=useState<[number,number]>([0,10]),[name,setName]=useState('My voice'),[consent,setConsent]=useState(false),[adding,setAdding]=useState(false)
  const [options,setOptions]=useState({remove_dc:true,trim_silence:false,normalize:false,denoise:false})
  const input=useRef<HTMLInputElement>(null),pending=useRef<string|null>(null)
  const profile=profiles.find(p=>p.id===selected),savedRef=profile?.references.find(r=>r.id===profile.active_reference)
  useEffect(()=>()=>{if(pending.current)api(`/references/${pending.current}`,'DELETE').catch(()=>{})},[])
  async function upload(file?:File){
    if(!file)return
    if(file.size>100*1024*1024){onError('Choose a recording smaller than 100 MB.');return}
    setBusy(true)
    try{
      if(pending.current)await api(`/references/${pending.current}`,'DELETE')
      pending.current=null;setReference(null)
      const data=new FormData();data.append('file',file)
      const ref=await api<Reference>('/references','POST',data)
      pending.current=ref.id;setReference(ref);setTrim([0,Math.min(ref.duration,12)])
    }catch(e){onError((e as Error).message)}finally{setBusy(false);if(input.current)input.current.value=''}
  }
  async function discard(){if(!reference)return;setBusy(true);try{await api(`/references/${reference.id}`,'DELETE');pending.current=null;setReference(null)}catch(e){onError((e as Error).message)}finally{setBusy(false)}}
  async function save(){
    if(!reference||!consent)return
    setBusy(true)
    try{
      await api(`/references/${reference.id}/process`,'POST',{start:trim[0],end:trim[1],...options})
      const p=adding&&profile?await api<Profile>(`/profiles/${profile.id}`,'PATCH',{add_reference:reference.id,active_reference:reference.id}):await api<Profile>('/profiles','POST',{name,reference_ids:[reference.id],consent})
      pending.current=null;setReference(null);await onSaved();onSelect(p.id)
    }catch(e){onError((e as Error).message)}finally{setBusy(false)}
  }
  return <section className="card reference-card"><div className="section-title"><span className="step">01</span><h2>Voice reference</h2><span className="tiny-label">YOUR SOUND</span></div>
    <label className="field-label" htmlFor="voice-select">Voice profile</label><div className="select-wrap"><select id="voice-select" value={selected} onChange={e=>onSelect(e.target.value)}><option value="">Create your first voice</option>{profiles.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select><ChevronDown size={15}/></div>
    {profile&&savedRef&&!reference&&<div className="saved-reference"><div className="saved-reference-title"><span className="avatar">{profile.name.slice(0,1).toUpperCase()}</span><div><strong>{profile.name}</strong><small>Saved locally</small></div><Check size={16} className="success"/></div><AudioPlayer url={`/api/references/${savedRef.id}/audio/processed`}/>{profile.references.length>1&&<label className="field-label">Active recording<select value={profile.active_reference} onChange={async e=>{try{await api(`/profiles/${profile.id}`,'PATCH',{active_reference:e.target.value});await onSaved()}catch(err){onError((err as Error).message)}}}>{profile.references.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>}<p className="hint">One selected recording conditions every chunk.{language!=='en'&&` For ${language==='hi'?'Hindi':'Telugu'}, a clear recording in that language helps pronunciation.`}</p></div>}
    {!reference&&<><div className="segmented"><button className={tab==='record'?'selected':''} onClick={()=>setTab('record')}>Record</button><button className={tab==='upload'?'selected':''} onClick={()=>setTab('upload')}>Upload audio</button></div>{tab==='record'?<Recorder onRecording={upload} onError={onError}/>:<div className={`dropzone ${drag?'dragging':''}`} role="button" tabIndex={0} aria-label="Upload a voice recording" onClick={()=>input.current?.click()} onKeyDown={e=>{if(e.key==='Enter'||e.key===' ')input.current?.click()}} onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);upload(e.dataTransfer.files[0])}}><UploadCloud size={28}/><h3>Drop your voice recording</h3><p>or <span>browse files</span></p><small>WAV, MP3, M4A, FLAC, OGG<br/>Up to 100 MB · 10 minutes</small></div>}</>}
    <input ref={input} type="file" className="sr-only" accept=".wav,.mp3,.m4a,.flac,.ogg" onChange={e=>upload(e.target.files?.[0])} aria-label="Choose voice audio file"/>
    {busy&&<div className="working-note" role="status"><span className="spinner"/>Processing your recording…</div>}
    {reference&&<div className="reference-editor"><div className="file-info"><FileAudio size={20}/><strong title={reference.name}>{reference.name}</strong><button className="icon-button" onClick={discard} disabled={busy} title="Delete and re-record" aria-label="Delete and re-record"><Trash2 size={15}/></button></div><div className="audio-meta"><span>{formatTime(reference.duration)}</span><span>{(reference.sample_rate/1000).toFixed(1)} kHz</span><span>{(reference.size/1024/1024).toFixed(1)} MB</span></div><AudioPlayer url={`/api/references/${reference.id}/audio/decoded`} trim={trim} onTrim={(start,end)=>setTrim([start,end])}/><div className="trim-label"><Scissors size={14}/>Select your best 6–15 seconds</div><div className="trim-fields"><label>Start (sec)<input type="number" min={0} max={Math.max(0,trim[1]-1)} step=".1" value={+trim[0].toFixed(2)} onChange={e=>setTrim([Math.max(0,Math.min(+e.target.value,trim[1]-1)),trim[1]])}/></label><label>End (sec)<input type="number" min={trim[0]+1} max={Math.min(reference.duration,trim[0]+30)} step=".1" value={+trim[1].toFixed(2)} onChange={e=>setTrim([trim[0],Math.min(reference.duration,trim[0]+30,Math.max(trim[0]+1,+e.target.value))])}/></label></div>{reference.warnings.map(w=><p className="warning" key={w}>{w}</p>)}<details className="advanced"><summary>Gentle audio cleanup</summary><div className="option-list">{([['remove_dc','Remove DC offset'],['trim_silence','Trim edge silence'],['normalize','Normalize reference volume'],['denoise','Reduce steady background noise']] as const).map(([key,label])=><label key={key}><input type="checkbox" checked={options[key]} onChange={e=>setOptions({...options,[key]:e.target.checked})}/>{label}</label>)}</div></details>{profile&&<label className="check-label"><input type="checkbox" checked={adding} onChange={e=>setAdding(e.target.checked)}/>Add to {profile.name}</label>}{!adding&&<label className="field-label">Profile name<input value={name} maxLength={80} onChange={e=>setName(e.target.value)} placeholder="Name your voice"/></label>}<label className="check-label consent"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>This is my voice, or I have explicit permission to use it.</label><button className="button primary full" disabled={busy||!consent||(!adding&&!name.trim())} onClick={save}><Plus size={16}/>{adding?'Add reference':'Save voice profile'}</button></div>}
    <div className="privacy-note"><ShieldCheck size={17}/><span>Your voice stays yours.<br/><strong>Stored and processed on this computer.</strong></span></div>
  </section>
}
