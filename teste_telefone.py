import pywhatkit as kit
import datetime

# Lista de formatos para testar
formatos = [
    "5511970553731",      # Formato 1: só números
    "+5511970553731",     # Formato 2: com +
    "55 119 7055-3731",   # Formato 3: com espaços
    "11970553731",        # Formato 4: sem DDD
]

mensagem = "🧪 Teste de formato de telefone!"

print("🔬 Testando formatos de telefone...")
print("="*40)

for i, telefone in enumerate(formatos, 1):
    try:
        print(f"\n📌 Teste {i}: {telefone}")
        agora = datetime.datetime.now()
        hora = agora.hour
        minuto = agora.minute + 2
        
        if minuto >= 60:
            minuto = minuto - 60
            hora = hora + 1
        
        kit.sendwhatmsg(telefone, f"{mensagem} (Formato {i})", hora, minuto)
        print(f"✅ Enviado com sucesso para {telefone}")
        break  # Se funcionar, para o teste
    except Exception as e:
        print(f"❌ Erro com formato {i}: {e}")