# Limitações e Problemas do Paper

**Paper:** *An IEEE 802.11a/g/p OFDM Receiver for GNU Radio*
**Autores:** Bastian Bloessl, Michele Segata, Christoph Sommer, Falko Dressler
**Publicação:** SRIF'13, Hong Kong, Agosto de 2013

**Documento:** síntese das limitações e problemas identificados ou assumidos pelos próprios autores.

---

## 1. Enquadramento

O paper apresenta o primeiro recetor OFDM para IEEE 802.11a/g/p implementado em GNU Radio, com operação em 20 MHz (802.11a/g) e 10 MHz (802.11p), sobre um Ettus USRP N210. O recetor cobre a camada física e o processo completo de descodificação até à MAC, e é disponibilizado como código aberto.

Os autores identificam limitações em três níveis:

1. limitações do estado da arte que motivam o trabalho;
2. limitações da arquitetura de receção proposta;
3. limitações da validação experimental.

---

## 2. Limitações do estado da arte (motivação)

Segundo os autores, a investigação experimental em OFDM estava limitada por dois extremos:

- **Hardware comercial (COTS):** permite apenas medições de potência recebida (RSS) e débito; a camada física e parte da MAC estão implementadas em ASICs, pelo que são estáticas. Não é possível integrar novos algoritmos de processamento de sinal. Para 802.11p não existia hardware de consumo, apenas protótipos dispendiosos.
- **Protótipos em FPGA:** oferecem elevado desempenho, mas são complexos, inflexíveis e exigem um esforço substancial para implementar um transceiver completo. O código não é facilmente reutilizável, verificável ou reproduzível por outros investigadores.

Além disso, o recetor OFDM pré-existente de Matt Ettus, baseado em *maximum likelihood* e correlação com sequência PN, **não suportava a largura de banda necessária** para 802.11a/g/p (20 MHz).

---

## 3. Limitações da implementação (assumidas pelos autores)

### 3.1 Deteção de trama (Secção 2.2)

- **Tamanho de trama limitado:** o número de amostras canalizadas para o resto do flowgraph é fixo, pelo que o tamanho das tramas que podem ser descodificadas fica limitado a um número configurável de símbolos OFDM.
- **Tramas consecutivas não são detetadas:** se outra trama chegar pouco depois da primeira, não é detetada. O caso concreto indicado é o **CTS imediatamente a seguir ao RTS**, que é perdido porque o recetor continua sincronizado na trama anterior (confirmado na Secção 3).
- **Custo do matched filtering:** a filtragem adaptada seria mais robusta para detetar uma sequência conhecida, mas exigiria **16 multiplicações complexas por amostra** em vez de apenas uma. Por isso, os autores usam matched filtering apenas numa fase posterior, que processa menos dados.
- **Mitigações sugeridas pelos autores:** configurar o número máximo de amostras de acordo com o número máximo de símbolos OFDM por trama para contornar a limitação de tamanho; e monitorizar a autocorrelação durante a cópia da trama, marcando o início de uma nova trama quando surge outro patamar. Esta segunda solução permitiria não perder tramas com pequeno intervalo temporal, como o CTS após o RTS.

### 3.2 Sincronização e correção de frequência (Secção 2.3)

- **CFO estimado apenas com a sequência curta:** os autores afirmam explicitamente que, na versão apresentada, usam apenas a *short training sequence* para estimar o desvio de frequência entre emissor e recetor. Não é explorada a estimativa com a sequência longa, o que limita a precisão e a robustez da correção.
- **Desvio de fase residual:** como os tempos de amostragem de emissor e recetor não estão sincronizados e o alinhamento de símbolos não é perfeito, surge um desvio de fase linear com a frequência. Este desvio é corrigido com as quatro subportadoras piloto, o que acrescenta dependência da estimativa de fase e do índice do símbolo.

### 3.3 Equalização e modulações suportadas (Secção 2.6)

- **Modelo de magnitude assumido:** o bloco de equalização assume que a magnitude das subportadoras tem forma *sinc*. Os autores verificaram que essa forma depende também do emissor, com diferenças entre transmissores, pelo que a equalização **necessita de melhorias**.
- **Restrição a BPSK e QPSK:** devido à limitação anterior, o recetor fica restrito a modulações BPSK e QPSK. Não suporta QAM-16 nem QAM-64.
- **Falta de estimação de canal sofisticada:** na Secção 4, os autores confirmam que não usam modulações de ordem superior porque o recetor está limitado a PSK por falta de implementações de algoritmos mais sofisticados de estimação de canal.

---

## 4. Limitações da validação experimental (Secções 3 e 4)

- **Validação de interoperabilidade, não de desempenho quantitativo:** o objetivo inicial era verificar a conformidade básica com 802.11a/g/p, e não medir métricas como PDR.
- **Ausência de registo de SNR:** o recetor não registra valores de SNR. Por isso, as curvas de PDR são apresentadas em função da potência de transmissão e os valores do eixo X são relativos, não absolutos.
- **Banda de 2,4 GHz evitada:** devido à elevada interferência nessa banda, as medições de 802.11a/g foram feitas nos 5 GHz.
- **Limitação do cartão Unex:** era o único cartão no laboratório que suportava injeção de pacotes a 5 GHz com o driver Linux por omissão, mas não permitia forçar um MCS arbitrário. Por isso, as medições de 802.11a/g ficaram limitadas a **BPSK 1/2 (6 Mbit/s)**.
- **802.11g apenas em modo OFDM puro:** o recetor só suporta OFDM puro, pelo que os testes com 802.11g usaram o modo ERP OFDM e não o modo compatível com 802.11b.
- **Testbed estático e de curto alcance:** as medições foram realizadas num ambiente de escritório, com cerca de 6 m entre antenas e um atenuador de 30 dB para provocar perda de pacotes. Não são avaliados cenários de mobilidade, Doppler ou canais veiculares representativos de 802.11p.
- **Âmbito estatístico limitado:** foram usadas tramas de 63 bytes a 5 pacotes/s, com 200 execuções para 802.11a e 30 execuções para 802.11p, e a comparação com hardware comercial foi feita com um único dispositivo (Air Live X.USB).
- **Métricas limitadas:** o paper apresenta PDR, mas não apresenta BER/PER, débito efetivo, latência, alcance ou desempenho em mobilidade.

---

## 5. Problemas práticos encontrados

- **Processamento em tempo real a 20 Msps:** foi necessário recorrer à biblioteca VOLK e a instruções SIMD para conseguir acompanhar o caudal da USRP num CPU convencional, sem alterações ao firmware da FPGA.
- **Compatibilidade com 802.11p:** a largura de banda de 10 MHz reduz para metade todos os débitos; os testes exigiram dispositivos DSRC específicos (Cohda MK2 e Unex DCMA-86P2).
- **Interferência em 2,4 GHz:** obrigou à realização das medições principais em 5 GHz.
- **Espaço físico limitado no laboratório:** obrigou à inserção de um atenuador de 30 dB antes da antena de transmissão para conseguir observar perda de pacotes.
- **Dependência de hardware específico:** a implementação foi ajustada para a Ettus USRP N210 com daughterboard XCVR2450; não é garantida a portabilidade para outras plataformas.

---

## 6. Quadro-resumo

| Limitação / Problema | Onde é assumida | Efeito | Comentário ou mitigação do autor |
|---|---|---|---|
| Número fixo de amostras canalizadas | Secção 2.2 | Tamanho máximo de trama limitado | Configurar o máximo de amostras pelo número máximo de símbolos OFDM |
| Tramas consecutivas não detetadas | Secções 2.2 e 3 | Perda de CTS após RTS | Monitorizar a autocorrelação durante a cópia e marcar novo patamar |
| Custo do matched filtering | Secção 2.2, nota 3 | 16 multiplicações complexas/amostra vs. 1 | Usar matched filtering apenas nas fases posteriores |
| CFO estimado só com sequência curta | Secção 2.3 | Menor precisão/robustez da correção | Não é apresentada mitigação nesta versão |
| Magnitude do canal assumida como sinc | Secção 2.6 | Equalização dependente do emissor | Necessita de melhorias futuras |
| Restrição a BPSK/QPSK | Secções 2.6 e 4 | Sem QAM-16/64; débitos mais baixos | Falta de estimação de canal sofisticada |
| Sem registo de SNR | Secção 4 | PDR em função da potência de transmissão, não da SNR | Valores do eixo X são relativos |
| Unex não permite MCS arbitrário | Secção 4 | 802.11a/g apenas com BPSK 1/2 | Usar Cohda MK2 para os quatro MCS em 802.11p |
| Interferência em 2,4 GHz | Secção 4 | Medições principais em 5 GHz | Banda menos ocupada |
| Testbed estático e curto | Secção 4 | Pouca representatividade de mobilidade/Doppler | Resultados válidos para cenários estáticos |
| Recetor só suporta OFDM puro | Secção 3 | Sem compatibilidade com 802.11b | Testes de 802.11g em ERP OFDM |

---

## 7. Conclusão

O paper é transparente quanto às limitações da sua proposta. As limitações mais relevantes são:

1. a **deteção de trama com número fixo de amostras**, que limita o tamanho das tramas e faz perder tramas consecutivas, em particular o CTS após o RTS;
2. a **correção de CFO baseada apenas na sequência curta**, com precisão limitada;
3. a **equalização de canal baseada numa forma sinc**, que restringe o recetor a BPSK e QPSK;
4. a **validação experimental estática e limitada**, sem SNR, sem mobilidade e com constrangimentos de hardware.

Estas limitações são razoáveis para um primeiro protótipo open-source e definem, em grande parte, o trabalho futuro indicado pelos autores: melhorar a deteção de tramas, refinar a sincronização e a estimação de canal, e alargar o suporte a modulações de ordem superior.

---

## 8. Nota de leitura

O texto indica tramas de **63 bytes** (30 bytes de cabeçalho MAC, incluindo 4 bytes de FCS, 8 bytes de LLC e 25 bytes de payload), mas a legenda da Figura 5 refere **95 bytes**. Trata-se de uma inconsistência documental do paper, não de uma limitação técnica da implementação.
