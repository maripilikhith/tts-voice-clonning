import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import ProductionControls,{pronunciationError} from './ProductionControls'
import {defaults,restoreSettings,type Health} from './api'
afterEach(cleanup)

it('only enables installed engines and clears the transcript when the reference changes',()=>{
  const onChange=vi.fn(),settings={...defaults,engine:'volt' as const,reference_text:'First recording.'}
  const {rerender}=render(<ProductionControls settings={settings} health={null} onChange={onChange} referenceId="first"/>)
  expect(screen.getByRole('option',{name:/Volt/})).toBeDisabled()
  expect(onChange).not.toHaveBeenCalled()
  rerender(<ProductionControls settings={settings} health={{engines:{volt:{downloaded:true}}} as Health} onChange={onChange} referenceId="second"/>)
  expect(screen.getByRole('option',{name:/Volt/})).toBeEnabled()
  expect(onChange).toHaveBeenCalledWith({reference_text:''})
})

it('edits literal pronunciation rules and blocks unfinished rules',()=>{
  const onChange=vi.fn(),settings={...defaults,pronunciations:[{written:'AI',spoken:''}]}
  render(<ProductionControls settings={settings} health={null} onChange={onChange}/>)
  expect(pronunciationError(settings)).toMatch(/Finish both/)
  fireEvent.change(screen.getByLabelText('Studio spoken word 1'),{target:{value:'A I'}})
  expect(onChange).toHaveBeenCalledWith({pronunciations:[{written:'AI',spoken:'A I'}]})
  fireEvent.click(screen.getByLabelText('Studio remove pronunciation 1'))
  expect(onChange).toHaveBeenCalledWith({pronunciations:[]})
})

it('restores validated production settings without accepting malformed browser drafts',()=>{
  const result=restoreSettings({engine:'volt',temperature:.75,speed:NaN,seed:-1,reference_text:'Saved words.',reference_text_reference:'ref',pronunciations:[{written:'AI',spoken:'A I'},null,{written:4}]},'te')
  expect(result).toMatchObject({engine:'volt',temperature:.75,speed:1,seed:42,language:'te',reference_text:'Saved words.',pronunciations:[{written:'AI',spoken:'A I'}]})
})

it('keeps an explicitly restored transcript paired with its own reference',()=>{
  const onChange=vi.fn(),{rerender}=render(<ProductionControls settings={defaults} health={null} onChange={onChange} referenceId="old"/>)
  rerender(<ProductionControls settings={{...defaults,reference_text:'Exact recording.',reference_text_reference:'restored'}} health={null} onChange={onChange} referenceId="restored"/>)
  expect(onChange).not.toHaveBeenCalled()
})
