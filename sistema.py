import pandas as pd
import datetime
import pywhatkit as kit
import time

# ========== CONFIGURAÇÕES ==========
STATUS_PRONTO = ['Preparado', 'Vol. sep.', 'Separação concluída', 'Volume liberado', 'Volume alocado']

# ========== 1. CARREGAR DADOS ==========
def carregar_dados():
    print("📂 Carregando dados...")
    cargas = pd.read_excel('dados/encosta.xlsx')
    frota = pd.read_excel('dados/frota.xlsx')
    fila = pd.read_excel('dados/fila_tms.xlsx')
    contatos = pd.read_excel('dados/contatos.xlsx')
    
    print(f"✅ Cargas: {len(cargas)} | Frota: {len(frota)} | Fila: {len(fila)} | Contatos: {len(contatos)}")
    return cargas, frota, fila, contatos

# ========== 2. FILTRAR CARGAS PRONTAS ==========
def filtrar_cargas_prontas(cargas):
    prontas = cargas[cargas['STATUS'].isin(STATUS_PRONTO)]
    prontas = prontas[prontas['PLACA'].isna() | (prontas['PLACA'] == '')]
    print(f"✅ {len(prontas)} cargas prontas para alocação")
    return prontas

# ========== 3. SUGERIR VEÍCULO ==========
def sugerir_veiculo(peso, cubagem, perfil, frota, fila):
    # Se for carga muito pesada, priorizar Carreta Trucada
    if peso > 25000:
        veiculos = fila[fila['Tipo'] == 'CARRETA TRUCADA']
        if not veiculos.empty:
            return veiculos.iloc[0]
    
    # Ordenar fila por tempo de marcação (mais antigo primeiro)
    fila_ordenada = fila.sort_values(['DataMarcacao', 'HoraMarcacao'])
    
    # Buscar veículos compatíveis com o perfil
    perfis_compativeis = []
    if 'TRUCK 16' in perfil:
        perfis_compativeis = ['TRUCK 16', 'TRUCK 18']
    elif 'TRUCK 18' in perfil:
        perfis_compativeis = ['TRUCK 18', 'TRUCKÃO']
    elif 'TRUCKÃO' in perfil:
        perfis_compativeis = ['TRUCKÃO', 'CARRETA']
    elif 'CARRETA' in perfil:
        perfis_compativeis = ['CARRETA']
    else:
        perfis_compativeis = ['TRUCK 16', 'TRUCK 18', 'TRUCKÃO', 'CARRETA', 'CARRETA TRUCADA']
    
    # Procurar na fila
    for _, veiculo in fila_ordenada.iterrows():
        if veiculo['Tipo'] in perfis_compativeis:
            capacidade = frota[frota['Tipo'] == veiculo['Tipo']]
            if not capacidade.empty:
                peso_max = capacidade.iloc[0]['Peso_Maximo_kg']
                cubagem_max = capacidade.iloc[0]['Cubagem_Maxima_m3']
                if peso <= peso_max and cubagem <= cubagem_max:
                    return veiculo
    
    return None

# ========== 4. ALOCAR ==========
def alocar_cargas(cargas_prontas, frota, fila):
    alocacoes = []
    for _, carga in cargas_prontas.iterrows():
        peso = carga['Peso']
        cubagem = carga['Cubagem']
        perfil = carga['PERFIL']
        
        veiculo = sugerir_veiculo(peso, cubagem, perfil, frota, fila)
        
        if veiculo is not None:
            alocacoes.append({
                'Carga': carga['Carga'],
                'Placa_Sugerida': veiculo['Placa'],
                'Tipo': veiculo['Tipo'],
                'Transportadora': veiculo['Transportadora'],
                'Observacao': 'Alocado automaticamente'
            })
            # Remover veículo da fila para não alocar duas vezes
            fila = fila[fila['Placa'] != veiculo['Placa']]
        else:
            alocacoes.append({
                'Carga': carga['Carga'],
                'Placa_Sugerida': None,
                'Tipo': None,
                'Transportadora': None,
                'Observacao': f'Sem veículo para {perfil} (P{peso}kg/C{cubagem}m³)'
            })
    
    return pd.DataFrame(alocacoes)

# ========== 5. GERAR MENSAGEM WHATSAPP ==========
def gerar_mensagem_whatsapp(alocacoes, contatos):
    print("\n📱 Gerando mensagens para WhatsApp...")
    
    alocacoes_com_veiculo = alocacoes[alocacoes['Placa_Sugerida'].notna()]
    
    if alocacoes_com_veiculo.empty:
        print("⚠️ Nenhuma alocação com veículo encontrada.")
        return pd.DataFrame()
    
    agrupado = alocacoes_com_veiculo.groupby('Transportadora')
    mensagens = []
    
    for transportadora, grupo in agrupado:
        if transportadora is None or transportadora == '':
            continue
        
        # Buscar telefone
        telefone = contatos[contatos['Transportadora'] == transportadora]['Telefone']
        if telefone.empty:
            print(f"⚠️ Telefone não encontrado para {transportadora}")
            continue
        
        telefone = str(telefone.iloc[0]).strip()
        
        # Montar mensagem
        data_hoje = datetime.datetime.now().strftime('%d/%m/%Y')
        msg = f"🧾 PROGRAMACÃO DO DIA {data_hoje}\n"
        msg += f"Transportadora: {transportadora}\n"
        msg += "-" * 30 + "\n"
        
        for _, linha in grupo.iterrows():
            msg += f"🚛 Carga {linha['Carga']} → Placa {linha['Placa_Sugerida']}\n"
        
        msg += "-" * 30 + "\n"
        msg += "✅ Favor confirmar recebimento."
        
        mensagens.append({
            'Transportadora': transportadora,
            'Telefone': telefone,
            'Mensagem': msg
        })
    
    print(f"✅ {len(mensagens)} mensagens geradas")
    return pd.DataFrame(mensagens)

# ========== 6. ENVIAR WHATSAPP (ATUALIZADO - SEM INTERVENÇÃO MANUAL) ==========
def enviar_whatsapp(mensagens):
    if mensagens.empty:
        print("⚠️ Nenhuma mensagem para enviar.")
        return
    
    print(f"\n📤 Preparando envio de {len(mensagens)} mensagens...")
    
    for _, msg in mensagens.iterrows():
        try:
            # Limpar e formatar o telefone
            telefone = str(msg['Telefone']).strip()
            telefone = telefone.replace(" ", "").replace("-", "").replace("(", "").replace(")", "").replace(".", "")
            
            # Garantir que o telefone tenha o formato +55...
            if not telefone.startswith('+'):
                if telefone.startswith('55'):
                    telefone = '+' + telefone
                else:
                    telefone = '+55' + telefone
            
            # Verificar se o número tem tamanho mínimo (com +55 e DDD = 13 caracteres)
            if len(telefone) < 13:
                print(f"⚠️ Telefone {telefone} parece incompleto. Pulando...")
                continue
            
            print(f"\n📤 Enviando para {msg['Transportadora']} ({telefone})...")
            print(f"📝 Mensagem:\n{msg['Mensagem']}")
            
            # ⚡ ENVIO AUTOMÁTICO - SEM PRECISAR APERTAR BOTÃO
            # O PyWhatKit vai abrir o WhatsApp Web, digitar a mensagem e enviar sozinho
            agora = datetime.datetime.now()
            hora = agora.hour
            minuto = agora.minute + 1
            
            if minuto >= 60:
                minuto = minuto - 60
                hora = hora + 1
            
            # Envia com fechamento automático da guia
            kit.sendwhatmsg(telefone, msg['Mensagem'], hora, minuto, wait_time=20, tab_close=True)
            print(f"✅ Mensagem enviada para {msg['Transportadora']} às {hora}:{minuto}")
            time.sleep(5)  # Espera 5 segundos entre envios
            
        except Exception as e:
            print(f"❌ Erro ao enviar para {msg['Transportadora']}: {e}")
            print(f"   Telefone usado: {telefone}")

# ========== 7. EXECUÇÃO PRINCIPAL ==========
def main():
    print("="*50)
    print("🚛 SISTEMA DE ALOCAÇÃO INTELIGENTE V1.0")
    print("="*50)
    
    # Carregar dados
    cargas, frota, fila, contatos = carregar_dados()
    
    # Filtrar cargas prontas
    cargas_prontas = filtrar_cargas_prontas(cargas)
    
    if cargas_prontas.empty:
        print("❌ Nenhuma carga pronta para alocação no momento.")
        return
    
    # Alocar
    print("\n⚡ Alocando veículos...")
    alocacoes = alocar_cargas(cargas_prontas, frota, fila)
    
    print("\n📋 RESULTADO DA ALOCAÇÃO:")
    print(alocacoes.to_string(index=False))
    
    # Perguntar se deseja enviar WhatsApp
    resposta = input("\n📱 Deseja enviar as mensagens pelo WhatsApp? (s/N): ")
    if resposta.lower() == 's':
        mensagens = gerar_mensagem_whatsapp(alocacoes, contatos)
        if not mensagens.empty:
            enviar_whatsapp(mensagens)
        else:
            print("⚠️ Nenhuma mensagem gerada para enviar.")
    else:
        print("✅ Alocação concluída sem envio de WhatsApp.")

if __name__ == "__main__":
    main()