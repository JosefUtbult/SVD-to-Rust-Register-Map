'''
MIT License

Copyright (c) 2024 Josef Utbult

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''

from string import ascii_letters
from xml.etree import ElementTree as ET

def format_description(tag):
    try:
        description = tag.text

        description = description.replace('\n', ' ').replace('\r', '')
        description = ' '.join(description.split())
        description = description.capitalize()

        # This is a weird case for some ESP32 SVD files. The description is just "a"...
        if description == 'A':
            return None

        return description

    except AttributeError:
        return None


def check_name(name):
    ok_letters = ascii_letters + '_0123456789'

    if not all(character in ok_letters for character in name):
        print(f'Non-allowed letters in name "{name}"')
        exit(1)


def build_field(field, register_name, field_index):
    try:
        field_name = field.find("./name").text
        field_offset = field.find("./bitOffset").text
        field_width = field.find("./bitWidth").text
        field_description = format_description(field.find("./description"))
    except AttributeError:
        print(f"Error: Unable to get field name and offset from SVG in register {register_name}, field {field_index}")
        exit(1)

    try:
        field_offset = int(field_offset)
    except ValueError:
        print(f"Error: Unable to get integer field offset from SVG in register {register_name}, field {field_index}")
        exit(1)

    try:
        field_width = int(field_width)
    except ValueError:
        print(f"Error: Unable to get integer field width from SVG in register {register_name}, field {field_index}")
        exit(1)

    check_name(field_name)

    return {
        "name": field_name,
        "offset": field_offset,
        "width": field_width,
        "description": field_description
    }


def get_dim(tag, tag_name):
    try:
        dim_count = tag.find("./dim").text
        dim_count = int(dim_count)
    except AttributeError:
        return None, None, None, tag_name
    except ValueError:
        print(f'Error: Unable to convert dim count "{dim_count}" to integer for register {tag_name}')
        exit(1)

    try:
        dim_increment = tag.find("./dimIncrement").text
        if ('0x' in dim_increment or '0X' in dim_increment):
            dim_increment = int(dim_increment, 16)
        else:
            dim_increment = int(dim_increment)
    except AttributeError:
        dim_increment = 1
    except ValueError:
        print(f'Error: Unable to convert dim increment "{dim_increment}" to integer for register {tag_name}')
        exit(1)

    try:
        dim_index_raw = tag.find("./dimIndex").text

        # For dim indices on the form "3-6"
        if '-' in dim_index_raw:
            dim_index_lower, dim_index_upper = dim_index_raw.split("-")

            try:
                dim_index_lower = int(dim_index_lower)
                dim_index_upper = int(dim_index_upper)
            except ValueError:
                print(f'Error: Unable iterate dim index from string "{dim_index_raw}" for register {tag_name}')
                exit(1)

            dim_index = list(range(dim_index_lower, dim_index_upper + 1))

        # For dim indices on the form "A,B,C"
        else:
            dim_index = dim_index_raw.split(',')

        if len(dim_index) != dim_count:
            print(f'Error: Dim indices {dim_index} does not match dim count "{dim_count}" for register {tag_name}')
            exit(1)

    except AttributeError:
        dim_index = None

    tag_name = tag_name.replace("[%s]", "{s}").replace("%s", "{s}")

    return dim_count, dim_increment, dim_index, tag_name


def build_register(register, groups, peripheral_group, register_index):
    try:
        register_name = register.find("./name").text
        register_address_offset = register.find("./addressOffset").text.replace('X', 'x')
        register_description = format_description(register.find("./description"))
    except AttributeError:
        print(f"Error: Unable to get register name and address from SVG in peripheral {peripheral_group}, register {register_index}")
        exit(1)

    dim_count, dim_increment, dim_index, register_name = get_dim(register, register_name)

    try:
        register_access = register.find("./access").text
    except AttributeError:
        register_access = None

    fields = []
    for field in register.findall("./fields/field"):
        fields.append(build_field(field, register_name, len(fields)))

    def add_reg(name, address_offset):
        check_name(name)
        if not name in groups[peripheral_group]:
            groups[peripheral_group][name] = {
                "address": address_offset,
                "description": register_description,
                "fields": fields,
                "access": register_access
            }
            return

        if groups[peripheral_group][name]['address'] != address_offset:
            print(f"ERROR: register {name} in group {peripheral_group} is duplicate, "
                f"but has different address offsets ({groups[peripheral_group][name]['address']} "
                f"and {address_offset})")
            exit(1)


    if dim_count:
        for index in range(dim_count):
            dim_number = index * dim_increment

            if dim_index:
                dim_name = register_name.format(s=dim_index[index])
            else:
                dim_name = register_name.format(s=index)

            try:
                dim_address_offset = hex(int(register_address_offset, 16) + dim_number)
            except ValueError:
                print(f'Error: Unable to add dim number "{dim_number}" to address "{register_address_offset}" for register {dim_name}')
                exit(1)

            add_reg(dim_name, dim_address_offset)

    else:
        add_reg(register_name, register_address_offset)


def filter_by_name(dict_list, name):
    res = list(filter(lambda instance: instance['name'] == name, dict_list))

    if len(res):
        return res

    return None


def build_interrupts(interrupts, peripheral, peripheral_name):
    local_interrupts = peripheral.findall("./interrupt")
    if local_interrupts is None:
        return []

    counter = 0
    for interrupt in local_interrupts:
        try:
            interrupt_name = interrupt.find("./name").text
            check_name(interrupt_name)
            interrupt_number = interrupt.find("./value").text

            try:
                interrupt_number = int(interrupt_number)
            except:
                print(f"Error: Unable to convert interrupt {interrupt_number} to an integer")
                exit(1)

            interrupt_description = format_description(interrupt.find("./description"))

            filtered_local_interrupts = filter_by_name(interrupts, interrupt_name)
            if not filtered_local_interrupts:
                interrupts.append({
                    "name": interrupt_name,
                    "number": interrupt_number,
                    "description": interrupt_description,
                    "valid": True
                })
            elif filtered_local_interrupts[0]['number'] != interrupt_number:
                print(f"Error: Duplicate interrupt name {interrupt_name} in {peripheral_name}, "
                    f"with different interrupt numbers ({interrupt_number} != {filtered_local_interrupts[0]['number']})")
                exit(1)

        except AttributeError:
            print(f"Error: Unable to get name or number from interrupt in peripheral {peripheral_name}, index {counter}")
            exit(1)

        counter += 1


def parse_interrupts(interrupts):

    if not len(interrupts):
        return

    interrupts.sort(key=lambda instance: instance['number'])

    for i in range(interrupts[-1]['number']):
        exists = len(list(filter(lambda instance: instance['number'] == i, interrupts))) > 0
        if not exists:
            interrupts.append({
                "name": "UNKNOWN",
                "number": i,
                "description": "Unknown interrupt",
                "valid": False
            })

    interrupts.sort(key=lambda instance: instance['number'])


def build_structures(root):
    address_width = root.find("./width").text

    peripherals = []
    groups = {}
    interrupts = []

    for peripheral in root.findall(".//peripheral"):
        try:
            peripheral_name = peripheral.find("./name").text
            peripheral_base_address = peripheral.find("./baseAddress").text.replace('X', 'x')
        except AttributeError:
            print("Failed to get name or base address from peripheral")
            continue

        check_name(peripheral_name)

        try:
            peripheral_desc = format_description(peripheral.find("./description"))
        except AttributeError:
            peripheral_desc = None

        try:
            peripheral_derived_from = peripheral.attrib['derivedFrom']
            peripheral_group = None
        except KeyError:
            peripheral_derived_from = None
            try:
                peripheral_group = peripheral.find("./groupName").text
            except AttributeError:
                peripheral_group = peripheral_name

        build_interrupts(interrupts, peripheral, peripheral_name)

        peripherals.append({
            "name": peripheral_name,
            "group": peripheral_group,
            "derived_from": peripheral_derived_from,
            "address": peripheral_base_address,
            "description": peripheral_desc
        })

        if peripheral_group:
            if not peripheral_group in groups:
                groups[peripheral_group] = {}

            counter = 0
            for register in peripheral.findall(".//register"):
                build_register(register, groups, peripheral_group, counter)
                counter += 1

    parse_interrupts(interrupts)

    return (peripherals, groups, interrupts, address_width)


def link_derived_groups(peripherals):
    for peripheral in peripherals:
        if peripheral['derived_from'] != None:
            derrived_peripheral = peripheral['derived_from']
            found = False
            for search_peripheral in peripherals:
                if search_peripheral['name'] == derrived_peripheral:
                    peripheral['group'] = search_peripheral['group']
                    found = True
                    break
            if not found:
                print(f"Error: Unable to find derived peripheral {derrived_peripheral} for {peripheral['name']}")
                exit(1)


def format_peripherals(peripherals):
    # Firstly, sort the peripherals based on address
    peripherals = sorted(peripherals, key=lambda peripheral: int(peripheral['address'], 16))

    # Select only the interesting keys from the peripheral dicts
    res = []
    for peripheral in peripherals:
        res.append({
            'name': peripheral['name'],
            'address': peripheral['address'],
            'description': peripheral['description'],
            'group': peripheral['group']
        })

    return res


def format_groups(groups):
    # Rebuild the group as a list of dicts with the name as a member value. This is done in this
    # later step, as it is easier to parse unique groups with its name as a key
    res = []
    for group_name in groups:
        registers = []
        for instance in groups[group_name]:
            registers.append({
                'name': instance,
                **groups[group_name][instance]
            })
        res.append({
            'name': group_name,
            'registers': registers
        })

    return res


def parse(filename):
    tree = ET.parse(filename)

    root = tree.getroot()
    peripherals, groups, interrupts, address_width = build_structures(root)
    link_derived_groups(peripherals)

    root_name = root.find("./name").text
    return {
        'target': root_name,
        'address_width': address_width,
        'peripherals': format_peripherals(peripherals),
        'groups': format_groups(groups),
        'interrupts': interrupts
    }

