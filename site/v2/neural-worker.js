// Heavy model loads only on explicit neural search, in a worker.
// Neither teacher query nor selected questions are sent to an inference service.
let modelPromise;
function getModel(info,request){
 if(!modelPromise){
  modelPromise=(async()=>{
   const {pipeline,env}=await import("./vendor/neural/transformers.web.min.js");
   env.allowLocalModels=false;env.useBrowserCache=true;env.backends.onnx.wasm.numThreads=1;
   const runtime=new URL("./vendor/neural/",import.meta.url).href;
   env.backends.onnx.wasm.wasmPaths=runtime;
   return pipeline("feature-extraction",info.model,{dtype:info.dtype,revision:info.revision,device:"wasm",progress_callback:p=>postMessage({request,progress:p})});
  })().catch(e=>{modelPromise=null;throw e});
 }
 return modelPromise;
}
self.onmessage=async({data:{request,text,info}})=>{
 try{const model=await getModel(info,request),out=await model("query: "+text,{pooling:"mean",normalize:true});postMessage({request,vector:Array.from(out.data)})}
 catch(e){postMessage({request,error:String(e?.message||e)})}
};
