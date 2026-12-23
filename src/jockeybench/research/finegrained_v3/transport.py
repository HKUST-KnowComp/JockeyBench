"""Provider transport that stops when the endpoint answers as another model."""
from types import FunctionType,SimpleNamespace
from jockeybench.research.policy_amortized import transport as original
from jockeybench.research.aligned.integrity import IntegrityFailure
from jockeybench.research.llm.agent import redact
from pathlib import Path
body=original.body

def checked_provider(module):
    def checked(service,settings,body,request_id,phase_key):
        if service.state.get('model_identity_hard_stop'):raise IntegrityFailure('An earlier response came from another model')
        expected = settings['model']
        served = settings.get('response_model', expected)
        if body.get('model')!=expected:raise IntegrityFailure('The request names another model than the provider file')
        result,attempt=module.request(service,settings,body,request_id,phase_key)
        if result.get('model')!=served:
            service.state['model_identity_hard_stop']={'expected':served,'observed':redact(result.get('model')),'request_id':request_id,'phase':phase_key,
                'redacted_response':redact(result),'provider_attempt':redact(attempt)}
            service.state['pending']=None
            service.persist()
            from .policy_builder import write
            root=None
            if getattr(service,'path',None):root=Path(service.path).parent
            elif getattr(getattr(service,'config',None),'managed_root',None):root=Path(service.config.managed_root).parent
            if root is not None:write(root/'model-identity-hard-stop.json',service.state['model_identity_hard_stop'])
            raise IntegrityFailure(f"The endpoint answered as {redact(result.get('model'))!r}, not {served!r}")
        return result,attempt
    return SimpleNamespace(request=checked)

request=FunctionType(original.request.__code__,{**original.request.__globals__,
    'provider':checked_provider(original.provider)},argdefs=original.request.__defaults__)
