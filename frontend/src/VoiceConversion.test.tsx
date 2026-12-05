import {useState} from 'react'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import VoiceConversion from './VoiceConversion'
import {defaults,type Health,type Job,type Profile} from './api'

vi.mock('./AudioPlayer',()=>({default:()=> <div>Converted audio player</div>}))
const fetchMock=vi.fn(),onUpdated=vi.fn()
const profile={id:'voice',name:'My voice',active_reference:'ref'} as Profile
const health={models:{conversion:{downloaded:true}}} as Health
const job={id:'conversion',settings:defaults,kind:'conversion',source_name:'guide.mp3',source_duration:4,status:'queued',profile_name:'My voice',chunks:[],completed_chunks:0,total_chunks:2} as unknown as Job
function Studio({initial=null}:{initial?:Job|null}){
  const [current,setCurrent]=useState(initial)
  return <VoiceConversion profiles={[profile]} selected="voice" onSelect={()=>{}} health={health} job={current} onJob={setCurrent} onUpdated={onUpdated} onVoices={()=>{}}/>
}
beforeEach(()=>{
  vi.stubGlobal('fetch',fetchMock)
  const OriginalURL=URL
  vi.stubGlobal('URL',class extends OriginalURL{static createObjectURL(){return 'blob:preview'}static revokeObjectURL(){}})
})
afterEach(()=>{cleanup();vi.clearAllMocks();vi.unstubAllGlobals()})

it('uploads the guide and chosen voice, polls progress, and exposes real downloads',async()=>{
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url==='/api/conversions'?job:{...job,status:'complete',completed_chunks:2,duration:4,audio_url:'/api/jobs/conversion/audio/wav'}}))
  render(<Studio/>)
  expect(screen.getByRole('button',{name:'Convert to my voice'})).toBeDisabled()
  const file=new File(['test media'],'guide.mp3',{type:'audio/mpeg'})
  fireEvent.change(screen.getByLabelText('Reference audio or video'),{target:{files:[file]}})
  fireEvent.click(screen.getByRole('button',{name:'Convert to my voice'}))
  await waitFor(()=>expect(fetchMock).toHaveBeenCalledWith('/api/conversions',expect.anything()))
  const body=fetchMock.mock.calls.find(([url])=>url==='/api/conversions')![1].body as FormData
  expect(body.get('profile_id')).toBe('voice');expect(body.get('file')).toBe(file)
  expect(await screen.findByText('Converted audio player',{}, {timeout:3000})).toBeInTheDocument()
  expect(screen.getByRole('link',{name:'Download WAV'})).toHaveAttribute('href','/api/jobs/conversion/audio/wav?download=true')
  expect(screen.getByRole('link',{name:'Download MP3'})).toHaveAttribute('href',expect.stringContaining('/audio/mp3'))
  expect(onUpdated).toHaveBeenCalled()
})

it('surfaces upload errors beside the action and permits a retry',async()=>{
  fetchMock.mockResolvedValue({ok:false,json:async()=>({detail:'No audio stream was found in this file.'})})
  render(<Studio/>)
  fireEvent.change(screen.getByLabelText('Reference audio or video'),{target:{files:[new File(['video'],'guide.mp4')]}})
  fireEvent.click(screen.getByRole('button',{name:'Convert to my voice'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('No audio stream')
  expect(screen.getByRole('button',{name:'Convert to my voice'})).toBeEnabled()
})

it('resumes an interrupted conversion without uploading the reference again',async()=>{
  fetchMock.mockResolvedValue({ok:true,json:async()=>job})
  render(<Studio initial={{...job,status:'interrupted'}}/>)
  fireEvent.click(screen.getByRole('button',{name:'Resume saved conversion'}))
  await waitFor(()=>expect(fetchMock).toHaveBeenCalledWith('/api/jobs/conversion/resume',expect.objectContaining({method:'POST'})))
  expect(fetchMock.mock.calls.some(([url])=>url==='/api/conversions')).toBe(false)
})
