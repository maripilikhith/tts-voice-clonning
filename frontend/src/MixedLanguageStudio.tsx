import {useEffect, useRef, useState} from 'react'
import {AudioLines, BookOpen, Check, FileText, LoaderCircle, Mic2, RotateCcw, SlidersHorizontal, Sparkles, Upload} from 'lucide-react'
import AudioPlayer from './AudioPlayer'
import ProductionControls,{pronunciationError} from './ProductionControls'
import AudioCleanup,{CleanupSelect} from './AudioCleanup'
import {activeStates, api, defaults, restoreSettings, formatTime, type Health, type Job, type Profile, type Settings} from './api'

export type MixedMode='tenglish'|'hinglish'
export const mixedDefaults=(language:'te'|'hi'):Settings=>({...defaults,language,sentence_pause:.2,paragraph_pause:.55})
const sections={
  tenglish:{title:'Tenglish',language:'te',native:'Telugu',scriptName:'తెలుగు',tagline:'తెలుగు మాటలు, English words — one flowing narration.',example:'నమస్కారం! ఈ రోజు మన new project గురించి మాట్లాడుకుందాం.\n\nFirst, మన goals clear గా define చేద్దాం. తర్వాత step by step ముందుకు వెళ్దాం.'},
  hinglish:{title:'Hinglish',language:'hi',native:'Hindi',scriptName:'देवनागरी',tagline:'हिंदी के साथ English — one flowing narration.',example:'नमस्ते! आज हम अपने new project के बारे में बात करेंगे।\n\nFirst, अपने goals clear करते हैं। फिर step by step आगे बढ़ेंगे।'},
} as const
const presets=[
  {name:'Conversational',description:'Normal pace, moderate expression.',speed:1,expressiveness:.5,cfg_weight:.5,sentence_pause:.2,paragraph_pause:.55},
  {name:'Calm',description:'A slower read with longer pauses.',speed:.95,expressiveness:.35,cfg_weight:.5,sentence_pause:.3,paragraph_pause:.7},
  {name:'Expressive',description:'More expression at a normal pace.',speed:1,expressiveness:.65,cfg_weight:.45,sentence_pause:.2,paragraph_pause:.55},
]
function savedDraft(mode:MixedMode){try{return localStorage.getItem(`voice-studio-${mode}-draft`)||''}catch{return ''}}
function savedSettings(mode:MixedMode,language:'te'|'hi'):Settings{
  try{const saved=JSON.parse(localStorage.getItem(`voice-studio-${mode}-settings`)||'null');return saved?restoreSettings(saved,language):mixedDefaults(language)}catch{return mixedDefaults(language)}
}
export type MixedStudioProps={profiles:Profile[];selected:string;onSelect:(id:string)=>void;health:Health|null;job:Job|null;
  onJob:(job:Job|null)=>void;restoreJob:Job|null;onUpdated:()=>void;onVoices:()=>void;onRefresh:()=>Promise<void>}

export default function MixedLanguageStudio({mode,profiles,selected,onSelect,health,job,onJob,restoreJob,onUpdated,onVoices,onRefresh}:MixedStudioProps&{mode:MixedMode}){
  const {title,language,native,scriptName,tagline,example}=sections[mode]
  const [script,setScript]=useState(()=>savedDraft(mode)),[settings,setSettings]=useState(()=>savedSettings(mode,language))
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[saved,setSaved]=useState(false)
  const [bitrate,setBitrate]=useState(192)
  const input=useRef<HTMLInputElement>(null)
  const callbacks=useRef({onJob,onUpdated});callbacks.current={onJob,onUpdated}
  const profile=profiles.find(p=>p.id===selected)
  const active=!!job&&activeStates.includes(job.status)
  const ready=settings.engine==='volt'?!!health?.engines?.volt?.downloaded:!!health?.models?.[language]?.downloaded
  const words=script.trim()?script.trim().split(/\s+/).length:0
  const preset=presets.find(p=>p.speed===settings.speed&&p.expressiveness===settings.expressiveness&&p.cfg_weight===settings.cfg_weight&&p.sentence_pause===settings.sentence_pause&&p.paragraph_pause===settings.paragraph_pause)
  const blocked=!health?'Connecting to the local server…':!ready&&settings.engine==='volt'?'Run setup-volt.bat, or select Classic.':!ready?`Install the ${native} ${language==='hi'?'multilingual ':''}model with setup-telugu.bat, then check again.`:pronunciationError(settings)?pronunciationError(settings):!profile?.active_reference?'Choose a saved voice profile first.':!script.trim()?`Add your ${native} + English text to begin.`:words>12000?'Split scripts longer than 12,000 words into smaller narrations.':''
  useEffect(()=>{
    setSaved(false)
    const timer=setTimeout(()=>{
      try{localStorage.setItem(`voice-studio-${mode}-draft`,script);localStorage.setItem(`voice-studio-${mode}-settings`,JSON.stringify(settings));setSaved(true)}catch{setSaved(false)}
    },400)
    return()=>clearTimeout(timer)
  },[mode,script,settings])
  useEffect(()=>{
    if(restoreJob){setScript(restoreJob.script);setSettings({...mixedDefaults(language),...restoreJob.settings,reference_text_reference:restoreJob.reference_id,language});setError('')}
  },[restoreJob,language])
  useEffect(()=>{
    if(!job||!active)return
    let alive=true,inFlight=false
    const tick=async()=>{
      if(inFlight)return
      inFlight=true
      try{
        const next=await api<Job>(`/jobs/${job.id}`)
        if(alive){callbacks.current.onJob(next);if(!activeStates.includes(next.status)){setError('');callbacks.current.onUpdated()}}
      }catch{if(alive)setError('Connection lost. Completed chunks are saved. Reconnecting…')}
      finally{inFlight=false}
    }
    const timer=setInterval(tick,1200)
    return()=>{alive=false;clearInterval(timer)}
  },[job?.id,active])
  async function run(action:()=>Promise<Job>){setBusy(true);setError('');try{onJob(await action());onUpdated()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  function generate(anotherTake=false,preview=false){
    if(blocked||active||busy)return
    const next={...settings,language,seed:anotherTake?(settings.seed+1)%4294967296:settings.seed}
    setSettings(next)
    void run(()=>api<Job>('/jobs','POST',{mode,profile_id:selected,script,settings:next,preview}))
  }
  function update<K extends keyof Settings>(key:K,value:Settings[K]){setSettings(s=>({...s,[key]:value}))}
  async function importText(file?:File){
    if(!file)return
    try{
      if(file.size>500000)throw new Error('Choose a UTF-8 TXT file under 500 KB.')
      const text=await file.text()
      if(text.length>100000)throw new Error('Split this text into sections of at most 100,000 characters.')
      setScript(text);setError('')
    }catch(e){setError((e as Error).message)}
  }
  const status=job?.cleaned_from&&active?(job.status==='queued'?'Waiting to clean your saved audio…':'Cleaning saved speech and smoothing the output…'):job?.status==='queued'?'Waiting for the local worker…':job?.status==='loading'?`Loading the ${native} + English voice model…`:job?.status==='assembling'?'Joining and mastering your narration…':job?.status==='cancelling'?'Finishing the current chunk before stopping…':`Reading chunk ${Math.min((job?.completed_chunks||0)+1,job?.total_chunks||1)} of ${job?.total_chunks||1}`
  return <section className="tenglish-page">
    <div className="page-heading"><div><div className="eyebrow"><span/>{native.toUpperCase()} + ENGLISH, TOGETHER</div><h1>{title}. <span>In your voice.</span></h1><p>{tagline}</p></div><span className="private-badge"><Check size={15}/>{native} model selected</span></div>
    <div className="tenglish-grid">
      <section className="card tenglish-editor">
        <div className="tenglish-card-title"><h2><FileText size={20}/>Your mixed-language script</h2><span>{saved?'Draft saved on this browser':'Draft stays in this section'}</span></div>
        <p>Write {native} in {scriptName} script and keep English words in English. Punctuation guides phrasing; blank lines separate paragraphs.</p>
        <div className="tenglish-tools"><button className="button secondary" onClick={()=>input.current?.click()}><Upload size={15}/>Import TXT</button>{!script&&<button className="text-button" onClick={()=>setScript(example)}>Try an example</button>}<input ref={input} type="file" className="sr-only" accept=".txt,text/plain" aria-label={`Import ${title} text`} onChange={e=>{void importText(e.target.files?.[0]);e.target.value=''}}/></div>
        <label className="sr-only" htmlFor={`${mode}-script`}>{native} + English script</label>
        <textarea id={`${mode}-script`} lang={language} spellCheck={false} maxLength={100000} value={script} onChange={e=>setScript(e.target.value)} placeholder={example}/>
        <div className="tenglish-stats"><span>{words.toLocaleString()} words · {script.length.toLocaleString()} characters</span><span>{native} + English · no translation</span></div>
        <div className="tenglish-guidance"><BookOpen size={18}/><p>For natural transitions, use a clean 6–15 second recording of your voice speaking {native} and English. Write abbreviations as you want them spoken, such as “A I”. If a name sounds wrong, try its phonetic spelling in {native}.</p></div>
      </section>
      <section className="card tenglish-settings">
        <h2><Mic2 size={20}/>Voice & delivery</h2>
        <label className="field-label">Your voice<select aria-label={`${title} voice`} value={selected} disabled={busy||active} onChange={e=>onSelect(e.target.value)}><option value="">Choose your saved voice</option>{profiles.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        {!profiles.length&&<button className="button secondary" onClick={onVoices}>Create a voice profile</button>}
        <ProductionControls prefix={title} settings={settings} health={health} disabled={busy||active} referenceId={profile?.active_reference} onChange={v=>setSettings(s=>({...s,...v}))}/><label className="field-label">Starting delivery<select aria-label={`${title} delivery`} value={preset?.name||'Custom'} onChange={e=>{const choice=presets.find(p=>p.name===e.target.value);if(choice){const {name,description,...values}=choice;setSettings(s=>({...s,...values}))}}}>{!preset&&<option value="Custom">Custom</option>}{presets.map(p=><option key={p.name}>{p.name}</option>)}</select></label>
        <p className="tenglish-hint">{preset?.description||'Your adjusted delivery settings.'} These presets set pace and pauses. Classic also uses expression and voice guidance.</p>
        <label className="tenglish-range"><span>Speaking pace<strong>{settings.speed.toFixed(2)}×</strong></span><input aria-label={`${title} speaking pace`} type="range" min="0.5" max="2" step=".05" value={settings.speed} onChange={e=>update('speed',+e.target.value)}/></label>
        {settings.engine!=='volt'&&<label className="tenglish-range"><span>Expression<strong>{settings.expressiveness.toFixed(2)}</strong></span><input aria-label={`${title} expression`} type="range" min="0" max="1" step=".05" value={settings.expressiveness} onChange={e=>update('expressiveness',+e.target.value)}/></label>}
        <CleanupSelect label={`${title} noise reduction`} value={settings.cleanup||'balanced'} onChange={v=>update('cleanup',v)}/>
        <details className="tenglish-advanced"><summary><SlidersHorizontal size={16}/>Fine-tune pauses & voice</summary><div className="tenglish-pause-grid">
          <label className="field-label">Sentence pause (s)<input aria-label={`${title} sentence pause`} type="number" min="0" max="3" step=".05" value={settings.sentence_pause} onChange={e=>update('sentence_pause',Math.max(0,Math.min(3,+e.target.value)))}/></label>
          <label className="field-label">Paragraph pause (s)<input aria-label={`${title} paragraph pause`} type="number" min="0" max="5" step=".05" value={settings.paragraph_pause} onChange={e=>update('paragraph_pause',Math.max(0,Math.min(5,+e.target.value)))}/></label>
          {settings.engine!=='volt'&&<label className="field-label">Voice guidance (CFG)<input aria-label={`${title} voice guidance`} type="number" min="0" max="1" step=".05" value={settings.cfg_weight} onChange={e=>update('cfg_weight',Math.max(0,Math.min(1,+e.target.value)))}/></label>}
          <label className="field-label">Take seed<input aria-label={`${title} take seed`} type="number" min="0" max="4294967295" value={settings.seed} onChange={e=>update('seed',Math.max(0,Math.min(4294967295,Math.floor(+e.target.value))))}/></label>
        </div><label className="check-label"><input type="checkbox" checked={settings.normalize} onChange={e=>update('normalize',e.target.checked)}/>Level final volume (up to −16 LUFS)</label></details>
        {error&&<p role="alert" className="warning">{error}</p>}
        {blocked&&<p className="tenglish-hint" id={`${mode}-blocked`}>{blocked}{!!health&&!ready&&<button className="text-button" onClick={()=>{void onRefresh().catch(()=>setError('Could not reach the server. Run start.bat and try again.'))}}>Check again</button>}</p>}
        <button className="button secondary" disabled={!!blocked||active||busy} onClick={()=>generate(false,true)}>Preview first chunk</button><button className="button primary full" aria-describedby={blocked?`${mode}-blocked`:undefined} disabled={!!blocked||busy||active} onClick={()=>generate()}>{busy||active?<LoaderCircle size={18} className="spin"/>:<Sparkles size={18}/>} {busy?'Starting narration…':active?(job?.cleaned_from?'Cleaning audio…':`Generating ${title}…`):`Generate ${title} audio`}</button>
        <p className="tenglish-hint tenglish-quality">A natural reference helps. Pronunciation and voice similarity can vary — listen and adjust before sharing.</p>
      </section>
    </div>
    <section className="card tenglish-result">
      <h2><AudioLines size={20}/>Your {title} narration{job&&<span className={`job-badge ${job.status}`}>{job.status}</span>}</h2>
      {!job?<p>Your {native} + English audio will appear here. It is saved in Generation History.</p>:<>
        <p>{job.profile_name} · {native} + English · {job.total_chunks} chunks{job.duration?` · ${formatTime(job.duration)}`:''}</p>
        {active&&<div className="generation-progress" role="status"><p>{status}</p><progress value={job.completed_chunks} max={job.total_chunks}/><div className="progress-bottom"><span>{job.completed_chunks}/{job.total_chunks} chunks saved{job.eta_seconds?` · About ${formatTime(job.eta_seconds)} remaining`:''}</span><button className="button secondary" disabled={busy||job.status==='cancelling'} onClick={()=>void run(()=>api<Job>(`/jobs/${job.id}/cancel`,'POST'))}>Cancel narration</button></div></div>}
        {job.error&&<p role="alert" className="warning">{job.error}</p>}
        {['failed','cancelled','interrupted'].includes(job.status)&&<button className="button secondary" disabled={busy} onClick={()=>void run(()=>api<Job>(`/jobs/${job.id}/resume`,'POST'))}>Resume saved narration</button>}
        {job.status==='complete'&&job.audio_url&&<><AudioPlayer key={`${job.id}-${job.settings.seed}`} url={`${job.audio_url}?v=${job.settings.seed}`}/><AudioCleanup key={`cleanup-${job.id}`} job={job} onJob={onJob} onUpdated={onUpdated}/><div className="tenglish-exports"><button className="button secondary" disabled={!!blocked||busy||active} onClick={()=>generate(true)}><RotateCcw size={16}/>Try another take</button><select aria-label={`${title} MP3 bitrate`} value={bitrate} onChange={e=>setBitrate(+e.target.value)}>{[128,192,256,320].map(v=><option key={v} value={v}>{v} kbps</option>)}</select><a className="button secondary" href={`/api/jobs/${job.id}/audio/mp3?bitrate=${bitrate}&download=true`} download>Download MP3</a><a className="button primary" href={`/api/jobs/${job.id}/audio/wav?download=true`} download>Download WAV</a></div><p className="tenglish-hint">Another take uses your current text and voice with a new seed. It offers a variation, not a guaranteed improvement.</p><a className="text-button" href={`/api/jobs/${job.id}/audio/srt?download=true`} download>Download estimated SRT</a></>}
        <details className="tenglish-saved"><summary>Saved text & individual paragraphs</summary><p lang={language}>{job.script}</p><button className="button secondary" onClick={()=>{setScript(job.script);setSettings({...mixedDefaults(language),...job.settings,language});onSelect(job.profile_id)}}>Use saved text & settings</button>{[...new Set(job.chunks.map(c=>c.paragraph))].map(p=><div className="paragraph-row" key={p}><p lang={language}>{job.chunks.filter(c=>c.paragraph===p).map(c=>c.text).join(' ')}</p><button className="button secondary" disabled={busy||active} onClick={()=>void run(()=>api<Job>(`/jobs/${job.id}/paragraphs/${p}/regenerate`,'POST'))}>Regenerate paragraph {p+1}</button></div>)}</details>
      </>}
    </section>
  </section>
}
