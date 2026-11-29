(async()=>{try{me=await api('me')}catch{}let n=new URLSearchParams(location.search).get('verify');if(n){menu();verify(n)}else home()})();
