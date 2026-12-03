import {useState} from 'react'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import TenglishStudio,{tenglishDefaults} from './TenglishStudio'
import type {Health,Job,Profile} from './api'

vi.mock('./AudioPlayer',()=>({default:()=> <div>Tenglish audio player</div>}))
const fetchMock=vi.fn(),onRefresh=vi.fn(async()=>{}),onUpdated=vi.fn()
const profile={id:'voice',name:'My voice',active_reference:'ref'} as Profile
const health={status:'ok',models:{en:{downloaded:true},te:{downloaded:true}}} as Health
const mixed='ఈ రోజు మన new project గురించి మాట్లాడుకుందాం. Let’s get started!'
const completed={id:'take',kind:'tenglish',script:mixed,profile_id:'voice',profile_name:'My voice',settings:{...tenglishDefaults},status:'complete',chunks:[],completed_chunks:1,total_chunks:1,duration:5,audio_url:'/api/jobs/take/audio/wav'} as unknown as Job
function Studio({initial=null,currentHealth=health,restore=null}:{initial?:Job|null;currentHealth?:Health;restore?:Job|null}){
  const [job,setJob]=useState(initial)
  return <TenglishStudio profiles={[profile]} selected="voice" onSelect={()=>{}} health={currentHealth} job={job} onJob={setJob} restoreJob={restore} onUpdated={onUpdated} onVoices={()=>{}} onRefresh={onRefresh}/>
}
beforeEach(()=>{localStorage.clear();vi.stubGlobal('fetch',fetchMock)})
afterEach(()=>{cleanup();vi.clearAllMocks();vi.unstubAllGlobals()})

it('submits mixed text intact to the Tenglish workflow with actual delivery settings',async()=>{
  fetchMock.mockResolvedValue({ok:true,json:async()=>completed})
  render(<Studio/>)
  expect(screen.getByRole('button',{name:'Generate Tenglish audio'})).toBeDisabled()
  fireEvent.change(screen.getByRole('textbox',{name:'Telugu + English script'}),{target:{value:mixed}})
  fireEvent.change(screen.getByRole('combobox',{name:'Tenglish delivery'}),{target:{value:'Calm'}})
  fireEvent.click(screen.getByRole('button',{name:'Generate Tenglish audio'}))
  await waitFor(()=>expect(fetchMock).toHaveBeenCalled())
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toMatchObject({mode:'tenglish',profile_id:'voice',script:mixed,settings:{language:'te',speed:.95,expressiveness:.35,sentence_pause:.3,paragraph_pause:.7}})
  expect(await screen.findByText('Tenglish audio player')).toBeInTheDocument()
  expect(screen.getByRole('link',{name:'Download WAV'})).toHaveAttribute('href','/api/jobs/take/audio/wav?download=true')
})

it('keeps its draft and settings separate from Voice Studio and restores them on reopening',async()=>{
  localStorage.setItem('voice-studio-script','Keep my English draft.')
  localStorage.setItem('voice-studio-language','en')
  const view=render(<Studio/>)
  fireEvent.change(screen.getByRole('textbox',{name:'Telugu + English script'}),{target:{value:mixed}})
  fireEvent.change(screen.getByRole('slider',{name:'Tenglish expression'}),{target:{value:'0.4'}})
  await waitFor(()=>expect(localStorage.getItem('voice-studio-tenglish-draft')).toBe(mixed))
  expect(localStorage.getItem('voice-studio-script')).toBe('Keep my English draft.')
  expect(localStorage.getItem('voice-studio-language')).toBe('en')
  view.unmount();render(<Studio/>)
  expect(screen.getByRole('textbox',{name:'Telugu + English script'})).toHaveValue(mixed)
  expect(screen.getByRole('slider',{name:'Tenglish expression'})).toHaveValue('0.4')
})

it('explains missing Telugu setup even if English is installed and allows checking again',async()=>{
  render(<Studio currentHealth={{...health,models:{...health.models!,te:{model:'telugu',downloaded:false,state:'unloaded',error:null}}}}/>)
  fireEvent.change(screen.getByRole('textbox',{name:'Telugu + English script'}),{target:{value:mixed}})
  expect(screen.getByRole('button',{name:'Generate Tenglish audio'})).toBeDisabled()
  expect(screen.getByText(/Install the Telugu model/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button',{name:'Check again'}))
  expect(onRefresh).toHaveBeenCalled()
})

it('makes a different take with the current draft and a new seed',async()=>{
  fetchMock.mockResolvedValue({ok:true,json:async()=>({...completed,id:'another'})})
  render(<Studio initial={completed} restore={completed}/>)
  fireEvent.click(screen.getByRole('button',{name:'Try another take'}))
  await waitFor(()=>expect(fetchMock).toHaveBeenCalled())
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toMatchObject({script:mixed,settings:{seed:43,language:'te'}})
})

it('polls a resumed saved narration and exposes the completed player',async()=>{
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/resume')?{...completed,status:'queued'}:completed}))
  render(<Studio initial={{...completed,status:'interrupted'}}/>)
  fireEvent.click(screen.getByRole('button',{name:'Resume saved narration'}))
  expect(await screen.findByText('Tenglish audio player',{}, {timeout:3000})).toBeInTheDocument()
  expect(fetchMock).toHaveBeenCalledWith('/api/jobs/take/resume',expect.objectContaining({method:'POST'}))
  expect(onUpdated).toHaveBeenCalled()
})

it('shows API failures beside Generate and permits retrying',async()=>{
  fetchMock.mockResolvedValue({ok:false,json:async()=>({detail:'Reference audio is unavailable.'})})
  render(<Studio restore={completed}/>)
  fireEvent.click(screen.getByRole('button',{name:'Generate Tenglish audio'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('Reference audio is unavailable.')
  expect(screen.getByRole('button',{name:'Generate Tenglish audio'})).toBeEnabled()
})
